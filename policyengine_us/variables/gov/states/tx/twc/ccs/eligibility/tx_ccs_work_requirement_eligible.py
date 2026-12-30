from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_member import (
    ccs_head_or_spouse,
    ccs_teen_family_parents,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_school_attendance import (
    TXCCSSchoolAttendance,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_teen_parent_applicant import (
    ccs_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


def ruled_out_for_all_children(person, year, child, first, second, linked):
    """Exclude a filer only when every eligible child's links rule them out."""
    if not np.any(linked):
        return person.filled_array(False)

    index = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    spouse = np.full(person.count, -1, dtype=int)
    for member in group_member_indices(person.marital_unit):
        # A parent and child can be paired by the marital unit inference.
        related = (
            (first == member)
            | (second == member)
            | (first[member] == index)
            | (second[member] == index)
        )
        partner = (member >= 0) & (unit[member] == unit) & (member != index) & ~related
        spouse = where(partner, member, spouse)

    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    person_id = person("person_id", year)
    both_known = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    # Keep named parents and stepparents, and preserve the fallback in
    # units with no eligible children or an unresolved child's residence.
    has_parent = (first >= 0) | (second >= 0)
    excluded = (
        person.spm_unit.any(child)
        & ~person.spm_unit.any(child & ~has_parent)
        & ~linked
        & ~((spouse >= 0) & linked[spouse])
    )
    # With only one known parent, the other slot is open unless the
    # filer or their spouse is that parent's own parent.
    parent = where(first >= 0, first, second)
    for member in group_member_indices(person.spm_unit):
        eligible = (member >= 0) & child[member]
        two_others = (
            both_known[member]
            & (parent_1[member] != person_id)
            & (parent_2[member] != person_id)
        )
        named = parent[member]
        grandparent = (first[named] == index) | (second[named] == index)
        married_to_grandparent = (spouse >= 0) & (
            (first[named] == spouse) | (second[named] == spouse)
        )
        excluded &= ~eligible | two_others | grandparent | married_to_grandparent
    return excluded


class tx_ccs_work_requirement_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS work requirement eligible"
    documentation = (
        "Enter parent_1_id and parent_2_id for the child and for a parent "
        "living with a grandparent, using each parent's person_id. Without "
        "links ruling them out, grandparents who file still count. "
        "In Dallas in 2026, a working mother in her mother's home and a couple "
        "with is_part_time_college_student can each receive $5,563.10 a year. "
        "Two grandparents' hours no longer qualify their dependent daughter "
        "for $5,713.65. Outside teen applications, size and income still use "
        "the whole unit. Excluding a nondependent grandmother would give "
        "$5,341.72 in the first example. Other study hours have no input. "
        "Enter tx_ccs_work_exempt for a parent caring for a disabled relative."
    )
    definition_period = MONTH
    # 40 TAC §809.50(a)–(c), PDF pages 32–33
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=32"
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.work_requirements

        person = spm_unit.members
        year = period.this_year
        is_exempt = person("tx_ccs_work_exempt", year)
        teen_applicant = person("tx_ccs_teen_parent_applicant", period)
        teen_family = person.spm_unit.any(teen_applicant)
        teen_family_parent = ccs_teen_family_parents(person, period)
        first, second = ccs_parent_indices(person, year)
        child = person("tx_ccs_eligible_child", period)
        parents = np.concatenate((first[child], second[child]))
        # Siblings can name the same parent. Count their hours only once.
        linked = np.bincount(parents[parents >= 0], minlength=person.count) > 0
        excluded = ruled_out_for_all_children(
            person, year, child, first, second, linked
        )
        filer = ccs_head_or_spouse(person, year) & ~excluded
        is_parent = where(teen_family, teen_family_parent, filer | linked)
        school = person("tx_ccs_school_attendance", period)
        # Monthly attendance overrides the annual student flag for a teen
        # applicant when tx_ccs_work_exempt was not explicitly supplied.
        if not has_input_for_period(person.simulation, "tx_ccs_work_exempt", year):
            is_exempt = where(
                teen_applicant
                & (school == TXCCSSchoolAttendance.NONE)
                & person("is_full_time_student", year),
                person("is_disabled", year),
                is_exempt,
            )
        is_exempt = is_exempt | (
            teen_applicant & (school == TXCCSSchoolAttendance.SECONDARY)
        )
        # Attendance alone can mean a single class.
        study_hours = (
            person("is_part_time_college_student", year) * p.half_time_study_hours
        )
        work_hours = person("weekly_hours_worked", year) + study_hours

        # Count non-exempt parents and calculate their total work hours
        is_non_exempt_parent = is_parent & ~is_exempt
        num_non_exempt_parents = spm_unit.sum(is_non_exempt_parent)
        total_work_hours = spm_unit.sum(where(is_non_exempt_parent, work_hours, 0))

        # Determine work hours requirement based on non-exempt parents
        # If 0-1 non-exempt parents: 25 hours
        # If 2+ non-exempt parents: 50 hours
        requirement = where(num_non_exempt_parents > 1, p.two_parent, p.single_parent)

        # The SPM unit is eligible if the non-exempt parents' combined work
        # hours meet the requirement, or if every parent is exempt.
        household_meets_work_requirement = total_work_hours >= requirement
        all_parents_exempt = num_non_exempt_parents == 0
        return household_meets_work_requirement | all_parents_exempt
