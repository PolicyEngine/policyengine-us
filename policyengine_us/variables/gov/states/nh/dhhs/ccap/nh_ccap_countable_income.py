from policyengine_us.model_api import *


def monthly_income_limit(annual_limit, dtype):
    # Monthly income can be reported directly or prorated from annual inputs.
    monthly_limit = (annual_limit / MONTHS_IN_YEAR).astype(dtype)
    prorated_limit = annual_limit.astype(dtype) / MONTHS_IN_YEAR
    return max_(monthly_limit, prorated_limit)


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

    def formula_2024(spm_unit, period, parameters):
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
        earnings = add(person, period, p.earned_sources)
        return add(spm_unit, period, p.sources) + spm_unit.sum(
            where(dependent_student, 0, earnings)
        )
