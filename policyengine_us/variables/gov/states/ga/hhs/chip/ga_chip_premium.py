from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import (
    enrolled_in_chip,
    switched_child,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income import (
    annual_income_in_cents,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def _entries(population, name, year):
    """Read this year's original rows before Core fills omissions with zero."""
    sim = population.simulation
    if not has_input_for_period(sim, name, year):
        return None
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    values = []
    for row in (situation or {}).get(population.entity.plural, {}).values():
        value = row.get(name)
        # The US builder moves entered wages to the pre-response variable.
        if name == "employment_income_before_lsr" and value is None:
            value = row.get("employment_income")
        if isinstance(value, dict):
            value = value.get(str(year), value.get(year.start.year))
        values.append(value)
    # A full-array set_input need not appear in the original situation.
    if not any(value is not None for value in values):
        return population(name, year)
    return np.resize(np.asarray(values, dtype=np.float64), population.count)


def _source_cents(amounts, entries, year):
    cents = annual_income_in_cents(amounts, year)
    if entries is None:
        return cents
    # At large incomes adjacent cents can share one float32 value. Use
    # the original entry only where it reproduces the stored amount.
    matches = entries.astype(amounts.dtype) == amounts
    return where(matches, annual_income_in_cents(entries, year), cents)


def _magi_cents(tax_unit, year):
    income = tax_unit("medicaid_magi", year)
    entries = _entries(tax_unit, "medicaid_magi", year)
    cents = _source_cents(income, entries, year)
    entered = tax_unit.filled_array(False) if entries is None else ~np.isnan(entries)
    if entered.all():
        return cents

    # Recover each earner's cents before combining them. Only use the
    # breakdown when it accounts for the return, including MAGI adjustments.
    person = tax_unit.members
    included = ~magi_dependents(person, year) | person(
        "medicaid_person_is_required_to_file", year
    )
    amounts = person("medicaid_magi_person", year) * included
    total = tax_unit.sum(amounts.astype(np.float64))
    wages = _entries(person, "employment_income_before_lsr", year)
    member_cents = tax_unit.sum(_source_cents(amounts, wages, year))
    matches = total.astype(income.dtype) == income
    return where(~entered & matches, max_(0, member_cents), cents)


class ga_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia PeachCare for Kids monthly premium"
    unit = USD
    documentation = (
        "Monthly Georgia PeachCare for Kids (separate CHIP) premium paid by "
        "the tax unit. Per-child monthly premium capped at a family maximum, "
        "tiered by the tax unit's income as a fraction of the federal "
        "poverty line. Defined monthly because premiums resumed mid-year, on "
        "2024-10-01. Manual 2194 charges no premium for children under age "
        "six, children in foster care, or American Indians and Alaska "
        "Natives. The state phased the "
        "2024 resumption in by renewal date - cases renewed before "
        "2024-10-01 owed no premium until their next renewal - which is "
        "not modeled, so premiums between October 2024 and September 2025 "
        "are overstated for continuing enrollees."
    )
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2194/",
        # PDF pages 136, 142
        "https://medicaid.georgia.gov/document/document/state-georgia-title-xxi-state-plan-080524-sa/download#page=136",
        "https://www.ecfr.gov/current/title-42/section-457.535",
        "https://dch.georgia.gov/announcement/2024-08-13/peachcare-kidsr-co-payments-and-premiums-resume-oct-1-2024",
    )

    def formula(tax_unit, period, parameters):
        # The child count is a count and the income level a ratio, so both are
        # read at the enclosing year rather than divided into monthly values.
        year = period.this_year
        person = tax_unit.members
        p = parameters(period).gov.states.ga.hhs.chip.premium
        # 42 CFR 457.10: premiums fall on enrollees, children who have the coverage.
        charged_child = (
            (
                person("is_chip_eligible_child", year)
                | switched_child(person, year, parameters)
            )
            & enrolled_in_chip(person, year)
            & (person("age", year) >= p.min_age)
            & ~person("is_in_foster_care", period)
            & ~person("is_american_indian_or_alaska_native_for_chip", year)
        )
        n_chip_children = tax_unit.sum(charged_child)
        name = "tax_unit_medicaid_income_level"
        entries = _entries(tax_unit, name, year)
        entered = (
            tax_unit.filled_array(False) if entries is None else ~np.isnan(entries)
        )
        income_level = tax_unit(name, year)
        if not entered.all():
            income_cents = _magi_cents(tax_unit, year)
            size = tax_unit("tax_unit_size", year) + add(
                tax_unit, year, ["current_pregnancies"]
            )
            state_group = tax_unit.household("state_group_str", year)
            guideline = fpg(size, state_group, year, parameters).astype(np.float64)

        def calc_premium(scale):
            # A lower income can have the same stored ratio as the cutoff.
            # Match stored thresholds only for directly entered ratios.
            bracket_income = where(entered, income_level.astype(np.float64), -np.inf)
            for threshold in scale.thresholds:
                if not np.isfinite(threshold):
                    continue
                exact = income_level == np.asarray(threshold, dtype=income_level.dtype)
                if not entered.all():
                    cutoff = np.rint(guideline * threshold * 100)
                    exact = where(entered, exact, income_cents >= cutoff)
                bracket_income = where(exact, threshold, bracket_income)
            return scale.calc(bracket_income)

        per_child = calc_premium(p.per_child)
        family_cap = calc_premium(p.family_cap)
        return min_(n_chip_children * per_child, family_cap)
