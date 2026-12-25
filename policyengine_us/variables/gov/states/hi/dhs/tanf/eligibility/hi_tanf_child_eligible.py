from policyengine_us.model_api import *


class hi_tanf_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies as a Hawaii TANF child"
    definition_period = MONTH
    # PDF pages 8-9
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8"
    )
    defined_for = StateCode.HI
    documentation = (
        "A child stays eligible for the month in which they turn 18. Enter "
        "monthly_age to show that month. The month of graduation has no input."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        # At 18, is_full_time_student is false unless it is entered. College
        # alone doesn't count.
        full_time_secondary = person("is_full_time_student", year) & (
            person("is_in_secondary_school", year)
            | ~person("is_full_time_college_student", year)
        )
        eligible_age = (age < 18) | ((age < 19) & full_time_secondary)
        return eligible_age & person("hi_tanf_lives_with_relative", period)
