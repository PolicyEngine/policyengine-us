from policyengine_us.model_api import *


class hi_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF nonexempt gross earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR 17-676-2 and 17-676-80(1), PDF pages 7, 57-58.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=7",
        # Hawaii TANF State Plan section 10.1.
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2010_07_01(person, period, parameters):
        gross_earned = person("tanf_gross_earned_income", period)
        age = person("age", period.this_year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        full_time_student = person("is_full_time_student", period.this_year)
        secondary_student = person("is_in_secondary_school", period.this_year)
        exempt = ((age < age_limit.non_student) & full_time_student) | (
            (age < age_limit.student) & secondary_student
        )
        return where(exempt, 0, gross_earned)
