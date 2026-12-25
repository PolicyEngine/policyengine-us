from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


class al_tanf_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying child for Alabama TANF"
    definition_period = MONTH
    reference = (
        # Ala. Admin. Code rr. 660-2-2-.15, .17, .20, and .36, PDF pages 13–15, 18, 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2023/10/DHR-FAD-595-Oct.23.pdf#page=1",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=2",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        birth_month = person("al_tanf_birth_month", year)
        has_birth_month = (birth_month >= 1) & (birth_month <= 12)
        month = period.start.month
        age = person("age", year) - (has_birth_month & (month < birth_month))
        turns_18_this_month = (
            has_birth_month & (month == birth_month) & (age == p.non_student)
        )
        school = person("al_tanf_secondary_school_status", period)
        is_student = where(
            school == school.possible_values.UNKNOWN,
            person("is_in_secondary_school", year),
            school == school.possible_values.FULL_TIME,
        )
        meets_age_test = (age >= 0) & (
            (age < p.non_student)
            | turns_18_this_month
            | (is_student & (age < p.student))
        )
        has_eligible_status = person("al_tanf_immigration_status_eligible", period)
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        adult = age >= p.non_student
        inferred_relative = (parent_1 >= 0) | (parent_2 >= 0)
        # Rule .20 includes siblings, even if the shared parent is absent.
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        if np.any((first != 0) | (second != 0)):
            rows = np.arange(person.count)
            for other in household_member_indices(person):
                sibling = (
                    (first != 0) & ((first == first[other]) | (first == second[other]))
                ) | (
                    (second != 0)
                    & ((second == first[other]) | (second == second[other]))
                )
                inferred_relative |= (
                    (other >= 0) & (other != rows) & adult[other] & sibling
                )
        relative = person("al_tanf_specified_relative_status", period)
        has_relative = where(
            relative == relative.possible_values.UNKNOWN,
            inferred_relative,
            relative == relative.possible_values.LIVES_WITH_RELATIVE,
        )
        return meets_age_test & has_eligible_status & has_relative
