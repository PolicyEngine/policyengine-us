from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class al_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Alabama TANF eligibility"
    definition_period = MONTH
    reference = (
        # Ala. Admin. Code rr. 660-2-2-.15, .17, .20, and .36, PDF pages 13–15, 18, 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2023/10/DHR-FAD-595-Oct.23.pdf#page=1",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=2",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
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
        has_other_adult = person.spm_unit.sum(adult) > adult
        inferred_relative = where(
            has_parent_ids(person, year),
            (parent_1 >= 0) | (parent_2 >= 0),
            has_other_adult,
        )
        relative = person("al_tanf_specified_relative_status", period)
        has_relative = where(
            relative == relative.possible_values.UNKNOWN,
            inferred_relative,
            relative == relative.possible_values.LIVES_WITH_RELATIVE,
        )
        has_eligible_child = spm_unit.any(
            meets_age_test & has_eligible_status & has_relative
        )
        return has_eligible_child & spm_unit("al_tanf_income_eligible", period)
