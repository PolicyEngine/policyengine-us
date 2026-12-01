from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    verified_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


def lives_with_marked_caretaker(person, year):
    caretaker = person("mo_tanf_is_non_parent_caretaker", year)
    household = person.household.reference_entity.members_entity_id
    own_index = np.arange(person.count)
    has_caretaker = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        has_caretaker |= (
            (member >= 0)
            & (member != own_index)
            & caretaker[member]
            & (household[member] == household)
        )
    return has_caretaker


class mo_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF dependent child"
    documentation = (
        "An age-eligible secondary student must be expected to finish school "
        "before turning 19. Full-time attendance and qualifying half-time "
        "attendance meet the study requirement. The model recognizes a "
        "student's tax dependency, verified co-resident parent or marked "
        "co-resident caretaker in their tax unit."
    )
    definition_period = MONTH
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.040",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0205-015-00/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("monthly_age", period)
        is_dependent = person("is_tax_unit_dependent", year)
        under_18 = (age < p.non_student) & (is_dependent | person("is_child", year))
        half_time = person("mo_tanf_attends_secondary_school_at_least_half_time", year)
        half_time_exception = half_time & (
            person("mo_tanf_half_time_student_meets_work_condition", year)
            | person("mo_tanf_half_time_student_has_verified_disability_barrier", year)
        )
        eligible_student = (
            (age < p.student)
            & person("is_in_secondary_school", year)
            & (person("is_full_time_student", year) | half_time_exception)
            & person("mo_tanf_expected_to_complete_secondary_school_before_19", year)
        )
        if not np.any(eligible_student):
            return under_18
        first, second = verified_parent_indices(person, year)
        lives_with_parent = (first >= 0) | (second >= 0)
        return under_18 | (
            eligible_student
            & (
                is_dependent
                | lives_with_parent
                | lives_with_marked_caretaker(person, year)
            )
        )
