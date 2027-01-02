from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)

_PUBLIC_PRE_RESPONSE_NAME = {
    base: public for public, base in PRE_RESPONSE_INPUTS.items()
}


def _is_numeric_scalar(value):
    return isinstance(value, (int, float, np.number)) and not isinstance(
        value, (bool, np.bool_)
    )


def _match_reported_value(reported, period, default):
    """Return (is_supplied, exact_float_or_None) for a situation entry."""
    if reported is None:
        return False, None
    if isinstance(reported, dict):
        exact = reported.get(str(period))
        if exact is None and period.unit == YEAR:
            exact = reported.get(period.start.year)
        if _is_numeric_scalar(exact):
            return True, float(exact)
        target_year = period.start.year
        for key, item in reported.items():
            if not _is_numeric_scalar(item):
                continue
            try:
                key_period = to_period(key)
            except Exception:
                continue
            if period.unit == YEAR and key_period.start.year == target_year:
                return True, None
            if (
                period.unit == MONTH
                and key_period.unit == YEAR
                and key_period.start.year == target_year
            ):
                return True, None
        return False, None
    if not _is_numeric_scalar(reported):
        return False, None
    if default is None:
        return False, None
    if period == default:
        return True, float(reported)
    if (
        period.unit == MONTH
        and default.unit == YEAR
        and default.start.year == period.start.year
    ):
        return True, None
    if period.unit == YEAR and default.start.year == period.start.year:
        return True, float(reported)
    return False, None


def reported_amount(population, name, period):
    """Recover reported cents and distinguish omitted rows from explicit zeros."""
    amount = population(name, period).astype(np.float64)
    simulation = population.simulation
    if not has_input_for_period(simulation, name, period):
        return amount, np.zeros_like(amount, dtype=bool)
    # Core fills missing rows of an input array with zeros. Only the original
    # situation distinguishes those rows, including for SimulationBuilder.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    records = (situation or {}).get(population.entity.plural)
    if not records or population.count % len(records):
        # Without matching individual records (e.g., microsimulation), every
        # row comes from the supplied array.
        return amount, np.ones_like(amount, dtype=bool)

    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    if default:
        default = to_period(default)

    alias = _PUBLIC_PRE_RESPONSE_NAME.get(name)
    if alias is not None and has_input_for_period(simulation, alias, period):
        alias = None
    axis_names = (name, alias) if alias is not None else (name,)

    base_count = len(records)
    repeats = population.count // base_count
    base_supplied = np.zeros(base_count, dtype=bool)
    base_exact = [None] * base_count
    for i, record in enumerate(records.values()):
        record = record or {}
        is_supplied, exact = False, None
        if alias is not None and alias in record:
            is_supplied, exact = _match_reported_value(
                record.get(alias), period, default
            )
        if not is_supplied:
            is_supplied, exact = _match_reported_value(
                record.get(name), period, default
            )
        if is_supplied:
            base_supplied[i] = True
            base_exact[i] = exact

    # Mark any entity index targeted by an axis for `name` (or its migrated alias).
    for axis_group in (situation or {}).get("axes") or ():
        for axis in axis_group or ():
            if isinstance(axis, dict) and axis.get("name") in axis_names:
                ax_idx = 0 if axis.get("index") is None else axis.get("index")
                if isinstance(ax_idx, int) and not isinstance(ax_idx, bool):
                    if 0 <= ax_idx < base_count:
                        base_supplied[ax_idx] = True
                        base_exact[ax_idx] = None

    if not base_supplied.any():
        # Input exists in the holder for `period` (e.g., via set_input)
        # without matching situation_input entries; honor all supplied rows.
        return amount, np.ones_like(amount, dtype=bool)

    supplied = np.tile(base_supplied, repeats)
    if repeats == 1:
        for i, exact in enumerate(base_exact):
            if exact is not None and np.float32(exact) == amount[i]:
                amount[i] = exact
    return amount, supplied


def income_amount(person, name, year):
    """Sum additive income components before Core rounds their total to float32."""
    amount, supplied = reported_amount(person, name, year)
    variable = person.entity.get_variable(name)
    parts = variable.adds
    if (
        isinstance(parts, list)
        and parts
        and not variable.subtracts
        and not variable.is_neutralized
        and not supplied.all()
    ):
        # This includes pre-response wages and any modeled wage adjustments.
        total = sum(income_amount(person, part, year) for part in parts)
        return where(supplied, amount, total)
    return amount


def posted_limit(spm_unit, period, p):
    """A zero row keeps the historical calculation for that family."""
    size = spm_unit("spm_unit_size", period.this_year)
    return where(
        spm_unit("md_ccs_enrolled", period),
        p.posted_limit.continuation.calc(size),
        p.posted_limit.initial.calc(size),
    )


def annual_countable_income(spm_unit, period, parameters, *, use_cents=None):
    p = parameters(period).gov.states.md.msde.ccs.income
    person = spm_unit.members
    year = period.this_year
    # COMAR .02B(28)(c)(v) treats a dealer's net proceeds as self-employment.
    # Apply (c)(xiii) to wages and business income, leaving unearned income intact.
    public_school = person("is_in_k12_school", year) & ~person(
        "is_in_k12_nonpublic_school", year
    )
    exempt = (person("age", year) < p.countable_income.earnings_exclusion_age) | (
        person("is_child", year) & public_school
    )
    if use_cents is None:
        use_cents = posted_limit(spm_unit, period, p) > 0
    round_source = spm_unit.project(use_cents)

    def annual_source(name):
        amount = income_amount(person, name, year).astype(np.float64)
        return where(round_source, np.round(amount, 2), amount)

    business = annual_source("self_employment_income") + annual_source(
        "md_ccs_business_property_sale_proceeds"
    )
    net_profit = 0
    unreported = 0
    if p.countable_income.farm_profit_in_effect:
        # COMAR 13A.14.06.03F(8)(a)(i) deducts expenses from gross income.
        # MSDE Family Portal guide (Nov 2025), p. 15, uses Schedule F line 9:
        # https://msde.maryland.gov/media/26128#page=15
        # Without line 9, profit already reflects expenses.
        missing = income_amount(person, "farm_gross_income_reported", year) < 0
        gross = annual_source("farm_gross_income_reported")
        profit = annual_source("farm_operations_income")
        business += max_(gross, 0)
        net_profit = where(missing, max_(profit, 0), 0)
        # A Schedule J election can cover profit entered by either spouse.
        elected = where(exempt, 0, max_(annual_source("farm_income"), 0))
        counted = where(exempt, 0, net_profit)
        unreported = where(
            spm_unit.any(~exempt & ~missing),
            0,
            max_(spm_unit.sum(elected) - spm_unit.sum(counted), 0),
        )
    income = where(
        exempt, 0, business * (1 - p.self_employment_deduction_rate) + net_profit
    )
    for source in p.countable_income.sources:
        amount = annual_source(source)
        income += where(exempt, 0, amount) if source == "employment_income" else amount
    return spm_unit.sum(income) + unreported


def annual_assessment(spm_unit, period, parameters, *, for_eligibility=False):
    """Keep full precision for the separate poverty-guideline copay waiver."""
    p = parameters(period).gov.states.md.msde.ccs.income
    use_cents = (posted_limit(spm_unit, period, p) > 0) & for_eligibility
    if has_input_for_period(spm_unit.simulation, "md_ccs_countable_income", period):
        monthly, supplied = reported_amount(spm_unit, "md_ccs_countable_income", period)
        # COMAR .03F(4)(d) multiplies the month by twelve and names no rounding.
        # Twelve rounded twelfths of $154,472 would be $154,472.04.
        annual = monthly * MONTHS_IN_YEAR
        if supplied.all():
            return annual
        return where(
            supplied,
            annual,
            annual_countable_income(spm_unit, period, parameters, use_cents=use_cents),
        )
    return annual_countable_income(spm_unit, period, parameters, use_cents=use_cents)


class md_ccs_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) countable income"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.02",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.03",
    )

    def formula(spm_unit, period, parameters):
        return annual_countable_income(spm_unit, period, parameters) / MONTHS_IN_YEAR
