from policyengine_us.model_api import *


def annual_countable_income(spm_unit, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    person = spm_unit.members
    year = period.this_year
    # K-12 attendance at ages 18 and 19 represents secondary school.
    in_school = person("is_in_k12_school", year) | person(
        "is_in_secondary_school", year
    )
    dependent_student = (
        person("nh_ccap_lives_with_specified_relative", year)
        & (person("age", year) < p.dependent_student_age_limit)
        & in_school
        & person("is_full_time_student", year)
    )
    # Pool annual sources before prorating. Dividing each member's
    # float32 wages first can push an exact limit into the next step.
    earned = np.zeros(person.count, dtype=np.float64)
    for source in p.earned_sources:
        earned += np.round(person(source, year).astype(np.float64), 2)
    annual = where(dependent_student, 0, earned)
    for source in p.sources:
        annual += np.round(person(source, year).astype(np.float64), 2)
    return spm_unit.sum(annual)


class nh_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire Child Care Scholarship Program countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://gc.nh.gov/rsa/html/XII/167/167-78.htm",
        "https://gc.nh.gov/rsa/html/XII/167/167-80.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
        return add(spm_unit, period, p.earned_sources + p.sources)

    def formula_2024(spm_unit, period, parameters):
        annual = annual_countable_income(spm_unit, period, parameters)
        return annual / MONTHS_IN_YEAR
