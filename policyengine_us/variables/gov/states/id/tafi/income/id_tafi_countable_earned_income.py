from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)

# Unique-cent float32 threshold (2^17 = $131,072): above this magnitude float32
# ULP exceeds $0.01, so component expansion is guarded per row.
_UNIQUE_CENT_LIMIT = 131_072.0


def _recover_annual_f64(values):
    """Recover exact float64 annual cents only when round-trip matches float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == values, annual_cents, raw_f64)


def _eval_annual_source_f64(entity, source, year, _depth=0):
    """Evaluate a YEAR source in float64, expanding pure adds aggregates."""
    raw = entity(source, year)
    sim = entity.simulation
    system = sim.tax_benefit_system
    var = system.variables[source]
    recovered_raw = _recover_annual_f64(raw)
    if (
        _depth >= 3
        or not isinstance(var.adds, (list, tuple))
        or len(var.adds) == 0
        or bool(getattr(var, "subtracts", None))
        or var.defined_for is not None
        or var.calculate_output is not None
        or var.end is not None
        or getattr(var, "formulas", None)
        or has_input_for_period(sim, source, year)
        or reform_changed_variable(system, source, year)
    ):
        return recovered_raw
    if not all(
        s in system.variables
        and system.variables[s].entity.key == entity.entity.key
        and system.variables[s].definition_period == YEAR
        for s in var.adds
    ):
        return recovered_raw
    total = np.zeros(entity.count, dtype=np.float64)
    within_cent_range = np.ones(entity.count, dtype=bool)
    for sub in var.adds:
        sv = _eval_annual_source_f64(entity, sub, year, _depth + 1)
        within_cent_range = within_cent_range & (np.abs(sv) < _UNIQUE_CENT_LIMIT)
        total = total + sv
    return where(within_cent_range, total, recovered_raw)


def _recover_monthly_f64(values, entity=None, variable_name=None, period=None):
    """Recover exact float64 monthly cents or k-month prorated shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values

    # For explicit inputs on a monthly variable, count how many months in the
    # calendar year share the same stored input value so partial-year k-month
    # allocations (k=2..11) are checked with their exact divisor k before k=12.
    if (
        entity is not None
        and variable_name is not None
        and period is not None
        and has_input_for_period(entity.simulation, variable_name, period)
    ):
        same_count = np.zeros(values.shape, dtype=np.int32)
        input_count = np.zeros(values.shape, dtype=np.int32)
        other_sum = np.zeros(values.shape, dtype=np.float64)
        other_err = np.zeros(values.shape, dtype=np.float64)
        for m in period.this_year.get_subperiods(MONTH):
            if has_input_for_period(entity.simulation, variable_name, m):
                # Read via entity() so child branches see branch-local inputs
                # and inherited parent inputs consistently without calculating.
                m_val = entity(variable_name, m)
                is_same = m_val == values
                same_count = same_count + is_same.astype(np.int32)
                input_count = input_count + 1
                other_sum = other_sum + where(is_same, 0.0, _recover_annual_f64(m_val))
                other_err = other_err + where(
                    is_same,
                    0.0,
                    np.spacing(np.abs(m_val).astype(np.float32)).astype(np.float64),
                )
        result = where(is_monthly_cent, monthly_cents, raw_f64)
        matched = is_monthly_cent.copy()
        for k in range(MONTHS_IN_YEAR, 0, -1):
            in_k = (~matched) & (same_count == k)
            if k == 1:
                in_k = in_k & (input_count == MONTHS_IN_YEAR)
            if not np.any(in_k):
                continue
            # When all 12 months have inputs (e.g. partial-year monthly input
            # plus annual total), reconstruct the annual total in cents first
            # so float32 subtraction error does not shift remaining/k.
            full_year_in_k = in_k & (input_count == MONTHS_IN_YEAR)
            annual_est = np.round(other_sum + raw_f64 * k, 2)
            ak = where(
                full_year_in_k,
                annual_est - other_sum,
                np.round(raw_f64 * k, 2),
            )
            prorated = ak / k
            exact_f32 = prorated.astype(np.float32)
            # Account for accumulated float32 subtraction error when Core
            # subtracts stored float32 monthly inputs from an annual total
            # before dividing by k, guarded below half a (1/k)-cent step.
            sub_err = where(
                full_year_in_k,
                (
                    np.spacing(np.abs(annual_est).astype(np.float32)).astype(np.float64)
                    + other_err
                )
                / k,
                0.0,
            )
            tol = 2.0 * sub_err + np.spacing(np.abs(values)).astype(np.float64)
            ulp_ok = (tol < (0.005 / k)) & (np.abs(raw_f64 - prorated) <= tol)
            mk = in_k & (
                (exact_f32 == values)
                | ((ak.astype(np.float32) / np.float32(k)) == values)
                | ulp_ok
            )
            result = where(mk, prorated, result)
            matched = matched | mk
        return result

    result = where(is_monthly_cent, monthly_cents, raw_f64)
    matched = is_monthly_cent.copy()
    a12 = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    m12 = (~matched) & (
        ((a12 / MONTHS_IN_YEAR).astype(np.float32) == values)
        | ((a12.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == values)
    )
    return where(m12, a12 / MONTHS_IN_YEAR, result)


def _resolve_param_path(parameters_at_period, path):
    node = parameters_at_period
    for part in path.split("."):
        node = getattr(node, part)
    return float(node)


def _sum_sources_for_unit_f64(spm_unit, period, parameters, sources, exempt_mask=None):
    """Sum arbitrary TANF income sources (person, group, stock, flow, or parameter) in float64."""
    person = spm_unit.members
    system = spm_unit.simulation.tax_benefit_system
    year = period.this_year
    annual_flow_total = np.zeros(spm_unit.count, dtype=np.float64)
    monthly_total = np.zeros(spm_unit.count, dtype=np.float64)

    def _apply_mask_and_sum(person_arr):
        if exempt_mask is not None:
            person_arr = where(exempt_mask, 0.0, person_arr)
        return spm_unit.sum(person_arr)

    for source in sources:
        if source not in system.variables:
            # Core supports parameter paths inside `adds` lists, evaluated per
            # person on Person-entity aggregate variables.
            param_val = _resolve_param_path(parameters(period), source)
            person_arr = np.full(person.count, param_val, dtype=np.float64)
            monthly_total = monthly_total + _apply_mask_and_sum(person_arr)
            continue

        var = system.variables[source]
        is_year = var.definition_period == YEAR
        is_stock = var.quantity_type == STOCK

        if var.entity.key == person.entity.key:
            if is_year:
                person_arr = _eval_annual_source_f64(person, source, year)
            else:
                person_arr = _recover_monthly_f64(
                    person(source, period), person, source, period
                )
        elif var.entity.key == spm_unit.entity.key:
            if is_year:
                unit_arr = _eval_annual_source_f64(spm_unit, source, year)
            else:
                unit_arr = _recover_monthly_f64(
                    spm_unit(source, period), spm_unit, source, period
                )
            person_arr = spm_unit.project(unit_arr)
        else:
            group_proj = getattr(person, var.entity.key)
            if is_year:
                person_arr = _recover_annual_f64(group_proj(source, year))
            else:
                person_arr = _recover_monthly_f64(group_proj(source, period))

        unit_sum = _apply_mask_and_sum(person_arr)
        if is_year and not is_stock:
            annual_flow_total = annual_flow_total + unit_sum
        else:
            monthly_total = monthly_total + unit_sum

    return annual_flow_total / MONTHS_IN_YEAR + monthly_total


def _age_eligible_dependent_child(person, period):
    year = period.this_year
    if str(period.start) >= "2019-04-11":
        # IDAPA 16.03.08.010.07 (4-11-19; renumbered .06 on 3-17-22): under 18.
        return person("is_child", year)
    # Historical IDAPA 16.03.08.010.07 (3-30-01 through 4-10-19): under 18,
    # or under 19 (including fractional ages 18.x) attending secondary school
    # full time. is_in_k12_nonpublic_school explicitly denotes full-time K-12.
    age = person("age", year)
    return (age < 18) | (
        (age < 19)
        & person("is_in_secondary_school", year)
        & (
            person("is_full_time_student", year)
            | person("is_in_k12_nonpublic_school", year)
        )
    )


def _countable_earned_income_f64(spm_unit, period, parameters):
    p = parameters(period).gov.states.id.tafi.income.earned
    person = spm_unit.members
    year = period.this_year
    age_eligible_child = _age_eligible_dependent_child(person, period)
    attends_school = (
        person("is_in_k12_school", year)
        | person("is_in_k12_nonpublic_school", year)
        | person("is_in_secondary_school", year)
        | person("is_full_time_student", year)
        | person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("four_year_college_student", year)
        | person("technical_institution_student", year)
    )
    # IDAPA 16.03.08.127: marriage removes dependent-child status permanently,
    # and subsequent separation, divorce, or widowhood does not restore it.
    filing_status = person.tax_unit("filing_status", year)
    files_married_or_surviving = (
        person("is_tax_unit_head_or_spouse", year) | (person.tax_unit.nb_persons() == 1)
    ) & (
        (filing_status == FilingStatus.SEPARATE)
        | (filing_status == FilingStatus.JOINT)
        | (filing_status == FilingStatus.SURVIVING_SPOUSE)
    )
    divorce_year = person("divorce_year", year)
    divorce_year_default = person.simulation.tax_benefit_system.variables[
        "divorce_year"
    ].default_value
    is_divorced = (divorce_year != divorce_year_default) & (
        divorce_year <= period.start.year
    )
    is_ever_married = (
        (person.marital_unit.nb_persons() >= 2)
        | person("is_tax_unit_spouse", year)
        | files_married_or_surviving
        | person("is_separated", year)
        | person("is_separated_under_decree", year)
        | person("is_surviving_spouse", year)
        | is_divorced
    )
    is_potential_dependent = age_eligible_child & ~is_ever_married
    # IDAPA 16.03.08.215.03 contains no separate-tax-filing exception; use
    # assistance-unit headship rather than tax-unit filing roles.
    is_hh_head = person("is_household_head", year)
    needs_head = spm_unit.project(~spm_unit.any(~is_potential_dependent | is_hh_head))
    age = person("age", year)
    oldest = age == spm_unit.project(spm_unit.max(age))
    has_younger_member = age > spm_unit.project(spm_unit.min(age))
    heads_unit = is_hh_head | (needs_head & oldest & has_younger_member)
    exempt = is_potential_dependent & attends_school & ~heads_unit

    # Read tanf_gross_earned_income unconditionally so Core tracks branch
    # dependencies and honors overrides/reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        gross_earned_unit = spm_unit.sum(
            where(
                exempt,
                0.0,
                _recover_monthly_f64(
                    monthly_gross, person, "tanf_gross_earned_income", period
                ),
            )
        )
    else:
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        gross_earned_unit = _sum_sources_for_unit_f64(
            spm_unit, period, parameters, sources, exempt_mask=exempt
        )

    countable = gross_earned_unit * float(p.countable_rate)
    return where(np.abs(countable) < 1e-12, 0.0, countable)


class id_tafi_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable earned income"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 010.06/.07, 125, 127, 215.03 (7-1-98), 252 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=16",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=17",
        "https://adminrules.idaho.gov/rules/2018%20Archive/16/160308.pdf#page=6",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        return _countable_earned_income_f64(spm_unit, period, parameters)
