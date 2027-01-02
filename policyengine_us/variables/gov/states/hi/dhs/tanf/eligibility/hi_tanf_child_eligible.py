from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    has_entry,
)


class hi_tanf_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies as a Hawaii TANF child"
    definition_period = MONTH
    # HAR 17-656.1-2 and 17-656.1-6(d).
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=4",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8",
    )
    defined_for = StateCode.HI
    documentation = (
        "A child stays eligible for the month in which they turn 18. Enter "
        "monthly_age to show that month. At 18, secondary enrollment counts "
        "as full time unless marked part time. A full-time student outside "
        "college also qualifies. The month of graduation has no input."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        secondary = person("is_in_secondary_school", year)
        full_time = full_time_student(person, period)
        assumed_full_time = secondary & ~has_entry(
            person, "is_full_time_student", period
        )
        full_time_secondary = (
            (assumed_full_time | full_time)
            & ~person("hi_tanf_part_time_secondary_student", year)
            & (secondary | ~person("is_full_time_college_student", year))
        )
        eligible_age = (age < 18) | ((age < 19) & full_time_secondary)
        return eligible_age & person("hi_tanf_lives_with_relative", period)
