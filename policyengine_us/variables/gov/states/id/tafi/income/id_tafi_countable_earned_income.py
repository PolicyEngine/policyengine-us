from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _recover_monthly_f64(values):
    """Recover exact float64 monthly cents or annual-cent/12 shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    annual_prorated = np.round(raw_f64 * MONTHS_IN_YEAR, 2) / MONTHS_IN_YEAR
    is_annual_cent = annual_prorated.astype(np.float32) == values
    return where(
        is_monthly_cent,
        monthly_cents,
        where(is_annual_cent, annual_prorated, raw_f64),
    )


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    return _recover_monthly_f64(entity(variable_name, period))


def _person_gross_earned_f64(person, period, parameters):
    # Read tanf_gross_earned_income unconditionally so Core tracks the
    # dependency for branch invalidation when a branch overrides it.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        return _recover_monthly_f64(monthly_gross)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total = total + _monthly_exact_f64(person, source, period)
    return total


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
    attends_school = person("is_in_k12_school", year) | person(
        "is_in_secondary_school", year
    )
    # IDAPA 16.03.08.127: marriage removes dependent-child status permanently,
    # and subsequent separation, divorce, or widowhood does not restore it.
    is_ever_married = (
        (person.marital_unit.nb_persons() >= 2)
        | person("is_tax_unit_spouse", year)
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
    return spm_unit.sum(where(exempt, 0.0, gross_earned)) * float(p.countable_rate)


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
