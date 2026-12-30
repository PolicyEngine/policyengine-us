from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
    possible_parent,
)


class ak_atap_pupil_earnings_disregarded(Variable):
    value_type = bool
    entity = Person
    label = "Dependent student's earnings disregarded for Alaska ATAP"
    documentation = (
        "Under 7 AAC 45.475 and 45.470, disregard a dependent child's earnings "
        "for full-time or part-time attendance. Enter is_in_k12_school as "
        "false for a teenager who has left school."
    )
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.475&secEnd=7.45.475",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470",
    )
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        year = period.this_year
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        secondary = person("is_in_secondary_school", year)
        child = person("age", year) < where(secondary, limit.student, limit.non_student)
        attends = (
            secondary
            | person("is_in_k12_school", year)
            | person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
        )
        parent = possible_parent(person, year) | (linked_child_count(person, year) > 0)
        return child & attends & ~parent & ~person("is_tax_unit_head_or_spouse", year)
