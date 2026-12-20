from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.income.id_tafi_countable_earned_income import (
    _monthly_exact_f64,
    _person_gross_earned_f64,
)


def _countable_unearned_f64(spm_unit, period, parameters):
    if has_input_for_period(
        spm_unit.simulation, "id_tafi_countable_unearned_income", period
    ):
        return _monthly_exact_f64(spm_unit, "id_tafi_countable_unearned_income", period)
    person = spm_unit.members
    if has_input_for_period(person.simulation, "tanf_gross_unearned_income", period):
        return spm_unit.sum(
            _monthly_exact_f64(person, "tanf_gross_unearned_income", period)
        )
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total = total + _monthly_exact_f64(person, source, period)
    return spm_unit.sum(total)


def _countable_earned_f64(spm_unit, period, parameters):
    if has_input_for_period(
        spm_unit.simulation, "id_tafi_countable_earned_income", period
    ):
        raw = spm_unit("id_tafi_countable_earned_income", period).astype(np.float64)
        return np.round(raw * MONTHS_IN_YEAR, 3) / MONTHS_IN_YEAR
    # Recompute exact float64 countable earned income to avoid float32 storage
    # error between id_tafi_countable_earned_income and subtraction here.
    p_earned = parameters(period).gov.states.id.tafi.income.earned
    person = spm_unit.members
    year = period.this_year
    age = person("age", year)
    if str(period.start) >= "2019-04-11":
        age_eligible_child = person("is_child", year)
    else:
        age_eligible_child = (age < 18) | (
            (age == 18)
            & person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
        )
    attends_school = person("is_in_k12_school", year) | person(
        "is_in_secondary_school", year
    )
    is_married = (person.marital_unit.nb_persons() >= 2) | person(
        "is_tax_unit_spouse", year
    )
    is_potential_dependent = age_eligible_child & ~is_married
    is_hh_head = person("is_household_head", year)
    needs_head = spm_unit.project(~spm_unit.any(~is_potential_dependent | is_hh_head))
    oldest = age == spm_unit.project(spm_unit.max(age))
    has_younger_member = age > spm_unit.project(spm_unit.min(age))
    heads_unit = is_hh_head | (needs_head & oldest & has_younger_member)
    exempt = is_potential_dependent & attends_school & ~heads_unit
    gross_earned = _person_gross_earned_f64(person, period, parameters)
    return spm_unit.sum(where(exempt, 0.0, gross_earned)) * float(
        p_earned.countable_rate
    )


class id_tafi_grant_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI grant standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.249",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.250",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.252",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        countable_earned = _countable_earned_f64(spm_unit, period, parameters)
        countable_unearned = _countable_unearned_f64(spm_unit, period, parameters)
        work_incentive = spm_unit("id_tafi_work_incentive_amount", period).astype(
            np.float64
        )
        max_grant = float(p.maximum_grant)

        # With earned: work_incentive - earned; Without: maximum_grant
        base = where(
            countable_earned > 0,
            work_incentive - countable_earned,
            max_grant,
        )
        return np.round(max_(base - countable_unearned, 0.0), 9)
