from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.oh.dcy.ccap.eligibility.oh_ccap_fpg import (
    outside_family,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _idle_second_parents(spm_unit, period, asked, active):
    """Find inactive adult co-parents missed by the tax-unit activity test."""
    year = period.this_year
    person = spm_unit.members
    units = spm_unit.members_entity_id
    rows = co_resident_parent_indices(person, year)
    # A single resolved parent or a count of children cannot identify a couple.
    parent_1, parent_2 = rows
    pair = (parent_1 >= 0) & (parent_2 >= 0)
    pair &= (units[parent_1] == units) & (units[parent_2] == units)
    second = np.zeros(person.count, dtype=bool)
    if not np.any(pair):
        return second

    minor = person("is_child", year)
    child = minor & ~person("is_in_foster_care", period)
    in_care = person("oh_ccap_eligible_child", period) & (
        person("childcare_hours_per_week", year) > 0
    )
    # OAC 5180:6-1-02(A)(2)(a)(vi) makes both parents caretakers of all
    # children in the family, even when the common child needs no care.
    needs_care = np.zeros(person.count, dtype=bool)
    for row in rows:
        needs_care[row[child & in_care & (row >= 0) & (units[row] == units)]] = True
    for own, other in (rows, rows[::-1]):
        linked = child & pair & asked[other] & (needs_care[own] | needs_care[other])
        second[own[linked]] = True

    # Preserve the existing result when activity or inability to provide
    # care cannot be determined from hours and full-time student status.
    unsettled = (
        person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("four_year_college_student", year)
        | person("technical_institution_student", year)
        | person("is_in_secondary_school", year)
        | person("is_disabled", year)
        | person("is_severely_disabled", year)
        | person("is_permanently_and_totally_disabled", year)
        | person("is_incapable_of_self_care", year)
        | person("is_in_work_program", period)
        | person("is_snap_work_program_participant", period)
        | (person("employment_income_before_lsr", year) != 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
        | (person("farm_operations_income", year) != 0)
        | (person("weekly_snap_work_program_hours", year) != 0)
        | (person("medicaid_community_engagement_work_program_hours", year) != 0)
        | (
            person(
                "medicaid_community_engagement_less_than_half_time_education_hours",
                year,
            )
            != 0
        )
        | person.spm_unit("receives_tanf", period)
    )
    return second & ~asked & ~active & ~minor & ~unsettled


class oh_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Ohio CCAP based on qualifying activity"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-02"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_caretaker = person(
            "is_tax_unit_head_or_spouse", period.this_year
        ) & ~outside_family(spm_unit, period, parameters)
        is_active = (person("weekly_hours_worked", period.this_year) > 0) | person(
            "is_full_time_student", period.this_year
        )
        has_caretaker = spm_unit.sum(is_caretaker) > 0
        all_caretakers_active = spm_unit.sum(is_caretaker & ~is_active) == 0
        all_caretakers_active &= ~spm_unit.any(
            _idle_second_parents(spm_unit, period, is_caretaker, is_active)
        )
        return (has_caretaker & all_caretakers_active) | spm_unit(
            "meets_ccdf_activity_test", period.this_year
        )
