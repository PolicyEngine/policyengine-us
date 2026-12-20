from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def _recover_annual_f64(values):
    """Recover exact float64 annual cents only when round-trip matches float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == values, annual_cents, raw_f64)


def _recover_monthly_f64(values, entity=None, variable_name=None, period=None):
    """Recover exact float64 monthly cents or annual-cent/k shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    result = raw_f64.copy()
    matched = monthly_cents.astype(np.float32) == values
    result = where(matched, monthly_cents, result)

    # Check standard 12-month division (both float64/12 and double-rounded
    # float32/12) for prorated annual inputs and custom formulas.
    a12 = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    m12 = (~matched) & (
        ((a12 / MONTHS_IN_YEAR).astype(np.float32) == values)
        | ((a12.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == values)
    )
    result = where(m12, a12 / MONTHS_IN_YEAR, result)
    matched = matched | m12

    # For explicit inputs allocated across fewer than 12 remaining months in
    # the year (e.g. a branch sets January then sets an annual input across
    # the remaining 11 months), count how many months share this input value
    # and test exact division by that count k.
    if (
        entity is not None
        and variable_name is not None
        and period is not None
        and not np.all(matched)
        and has_input_for_period(entity.simulation, variable_name, period)
    ):
        same_count = np.zeros(values.shape, dtype=np.int32)
        for m in period.this_year.get_subperiods(MONTH):
            if has_input_for_period(entity.simulation, variable_name, m):
                m_val = entity(variable_name, m)
                same_count = same_count + (m_val == values).astype(np.int32)
        for k in range(11, 1, -1):
            in_k = (~matched) & (same_count == k)
            if not np.any(in_k):
                continue
            ak = np.round(raw_f64 * k, 2)
            mk = in_k & (
                ((ak / k).astype(np.float32) == values)
                | ((ak.astype(np.float32) / np.float32(k)) == values)
            )
            result = where(mk, ak / k, result)
            matched = matched | mk
    return result


def _sum_person_sources_f64(person, period, sources, fallback_monthly):
    """Sum annual sources before dividing by 12 to avoid cancellation residue."""
    system = person.simulation.tax_benefit_system
    if any(system.variables[s].entity.key != person.entity.key for s in sources):
        return _recover_monthly_f64(fallback_monthly)
    annual_total = np.zeros(person.count, dtype=np.float64)
    monthly_total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        var = system.variables[source]
        if var.definition_period == YEAR:
            annual_total = annual_total + _recover_annual_f64(
                person(source, period.this_year)
            )
        else:
            monthly_total = monthly_total + _recover_monthly_f64(
                person(source, period), person, source, period
            )
    return annual_total / MONTHS_IN_YEAR + monthly_total


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core tracks the
    # dependency for branch invalidation when a branch overrides it.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        return _recover_monthly_f64(
            monthly_gross, person, "tanf_gross_earned_income", period
        )
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    return _sum_person_sources_f64(person, period, sources, monthly_gross)


def _age_eligible_dependent_child(person, period):
    year = period.this_year
    if str(period.start) >= "2019-04-11":
        # IDAPA 16.03.08.010.07 (4-11-19; renumbered .06 on 3-17-22): under 18.
        return person("is_child", year)
    # Historical IDAPA 16.03.08.010.07 (3-30-01 through 4-10-19): under 18,
    # or under 19 (including fractional ages 18.x) attending secondary school
    # full time.
    age = person("age", year)
    return (age < 18) | (
        (age < 19)
        & person("is_in_secondary_school", year)
        & person("is_full_time_student", year)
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
    )
    # IDAPA 16.03.08.127: marriage removes dependent-child status permanently,
    # and subsequent separation, divorce, or widowhood does not restore it.
    files_married_separate = person("is_tax_unit_head_or_spouse", year) & (
        person.tax_unit("filing_status", year) == FilingStatus.SEPARATE
    )
    is_ever_married = (
        (person.marital_unit.nb_persons() >= 2)
        | person("is_tax_unit_spouse", year)
        | files_married_separate
        | person("is_separated", year)
        | person("is_separated_under_decree", year)
        | person("is_surviving_spouse", year)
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
    gross_earned = _person_gross_earned_f64(person, period, parameters)
    countable = spm_unit.sum(where(exempt, 0.0, gross_earned)) * float(p.countable_rate)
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
