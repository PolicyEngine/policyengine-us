from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.eligibility.vt_ccfap_eligible_child import (
    vt_ccfap_eligible_child,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


class vt_ccfap_meets_activity_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP service need test"
    reference = (
        # PDF pages 7-9
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=7",
        # PDF pages 3-4
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula(spm_unit, period):
        person = spm_unit.members
        year = period.this_year
        is_adult = person("is_adult", year)
        disabled = person("is_disabled", year)
        return spm_unit.any(
            (is_adult & _has_caretaker_service_need(person, year)) | disabled
        ) | spm_unit("meets_ccdf_activity_test", year)

    def formula_2009_02_09(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # The service need test uses the child requirements before assets.
        eligible_child = vt_ccfap_eligible_child.formula(person, period, parameters)
        has_service_need = _has_caretaker_service_need(person, year)
        caretakers_meet_need = _caretakers_meet_service_need(
            person, year, has_service_need
        )
        # Each eligible child's resident caretakers must have a service need.
        all_caretakers_qualify = ~spm_unit.any(eligible_child & ~caretakers_meet_need)
        is_adult = person("is_adult", year)
        disabled = person("is_disabled", year)
        child_health_need = spm_unit.any((eligible_child | ~is_adult) & disabled)

        return (
            where(
                spm_unit.any(eligible_child),
                all_caretakers_qualify,
                spm_unit.any(is_adult & has_service_need),
            )
            | child_health_need
            | spm_unit("meets_ccdf_activity_test", year)
        )


def _has_caretaker_service_need(person, year):
    return (
        (person("employment_income", year) > 0)
        | (person("total_self_employment_income", year) > 0)
        | person("is_full_time_college_student", year)
        | person("is_disabled", year)
    )


def _caretakers_meet_service_need(person, year, has_service_need):
    first, second = co_resident_parent_indices(person, year)
    has_linked_parent = (first >= 0) | (second >= 0)
    linked_parent_without_need = ((first >= 0) & ~has_service_need[first]) | (
        (second >= 0) & ~has_service_need[second]
    )

    home = person.household.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", year)
    has_filer, filer_without_need = _resident_filers(
        person.tax_unit, home, filer, has_service_need
    )
    # A sole linked filer can have a second caretaker in their own tax unit.
    linked_parent = where(first >= 0, first, second)
    sole_linked_filer = ((first >= 0) ^ (second >= 0)) & filer[linked_parent]
    linked_cofiler_without_need = sole_linked_filer & filer_without_need[linked_parent]

    # If the child's filers live elsewhere, use adult filers in their resident family.
    resident_filer, resident_filer_without_need = _resident_filers(
        person.spm_unit, home, filer & person("is_adult", year), has_service_need
    )
    unlinked_caretakers_qualify = where(
        has_filer, ~filer_without_need, resident_filer & ~resident_filer_without_need
    )
    return where(
        has_linked_parent,
        ~(linked_parent_without_need | linked_cofiler_without_need),
        unlinked_caretakers_qualify,
    )


def _resident_filers(group, home, filer, has_service_need):
    row = np.arange(home.size)
    has_filer = np.zeros(home.size, dtype=bool)
    filer_without_need = np.zeros_like(has_filer)
    for member in group_member_indices(group):
        resident_filer = (
            (member >= 0) & (member != row) & (home[member] == home) & filer[member]
        )
        has_filer |= resident_filer
        filer_without_need |= resident_filer & ~has_service_need[member]

    return has_filer, filer_without_need
