from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class medicaid_non_filer_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child-age eligible for Medicaid MAGI non-filer household rules"
    definition_period = YEAR
    documentation = (
        "The ordinary limit is under 19. New York also includes full-time "
        "students aged 19 and 20 whose own parent IDs identify a parent at home. "
        "The adult group's child coverage requirement has its own age limit."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(3)(iv)"
    )

    def formula(person, period, parameters):
        p = parameters(period.this_year).gov.hhs.medicaid.household
        state = person.household("state_code_str", period.this_year)
        age = person("age", period.this_year)
        student = person("is_full_time_student", period.this_year)
        first, second = co_resident_parent_indices(person, period)
        return (age < p.child_age_limit.non_student) | (
            p.uses_full_time_student_under_21_rule[state].astype(bool)
            & student
            & (age < p.child_age_limit.student)
            & ((first >= 0) | (second >= 0))
        )
