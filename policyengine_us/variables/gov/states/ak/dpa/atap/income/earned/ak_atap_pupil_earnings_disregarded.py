from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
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
        "for full-time or at least half-time attendance. Enter "
        "is_in_k12_school as false for a teenager who has left school and as "
        "true for every other pupil. Enter is_full_time_student as false for "
        "a part-time pupil aged 18, who no longer counts as a child under "
        "45 CFR 260.30. Enter this variable as false below half-time."
    )
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.475&secEnd=7.45.475",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470",
        "https://www.law.cornell.edu/cfr/text/45/260.30",
    )
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        year = period.this_year
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        secondary = person("is_in_secondary_school", year)
        # Only an entered false marks part-time attendance.
        part_time = reported(person, "is_full_time_student", year) & ~person(
            "is_full_time_student", year
        )
        child = person("age", year) < where(
            secondary & ~part_time, limit.student, limit.non_student
        )
        attends = (
            secondary
            | person("is_in_k12_school", year)
            | person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
        )
        parent = possible_parent(person, year) | (linked_child_count(person, year) > 0)
        return child & attends & ~parent & ~person("is_tax_unit_head_or_spouse", year)
