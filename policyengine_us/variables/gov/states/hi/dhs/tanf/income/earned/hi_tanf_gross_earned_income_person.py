from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    is_full_time_employed,
    monthly_income_by_source,
)


class hi_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF nonexempt gross earned income per person"
    definition_period = MONTH
    reference = (
        # PDF pages 7 and 57–58.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=7",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula_2009_07_01(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf
        year = period.this_year
        age = person("age", year)
        part_time_college = person("is_part_time_college_student", year)
        full_time = person("is_full_time_student", year) & ~part_time_college
        secondary = person("is_in_secondary_school", year)
        school = (age < 18) & (full_time | part_time_college | secondary)
        school |= (age == 18) & secondary
        exempt = school & (
            full_time | ~is_full_time_employed(person, period, p.eligibility)
        )
        gross = monthly_income_by_source(person, period, parameters, "earned")
        return where(person("hi_tanf_income_member", period) & ~exempt, gross, 0)

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)
