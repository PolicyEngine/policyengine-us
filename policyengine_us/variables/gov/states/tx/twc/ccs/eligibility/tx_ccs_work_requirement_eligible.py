from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.copay.tx_ccs_board_copay import (
    ccs_children_in_care,
)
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
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    household_member_indices,
    linked_child_count,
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


def parent_by_count(person, period, child, linked, first, second):
    # The count covers the whole home, including grown children. Only
    # infer a parent if the count requires a child in this CCS family.
    year = period.this_year
    count = person("own_children_in_household", year)
    if not np.any(count > 0):
        return person.filled_array(False)
    age = person("age", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    open_slot = (parent_1 == 0) | (parent_2 == 0)
    eligible = person("tx_ccs_eligible_child", period)
    index = np.arange(person.count)
    linked_outside = person.filled_array(False)
    possible_grown = np.zeros(person.count, dtype=int)
    possible_sibling = np.zeros(person.count, dtype=int)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    parent_of_filer = person("is_parent_of_filer_or_spouse", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    # Every named child uses one count, even across units or at close ages.
    resident_first, resident_second = co_resident_parent_indices(person, year)
    named_count = linked_child_count(person, year)
    outside = named_count.copy()
    available = np.zeros(person.count, dtype=int)

    def outside_option(member):
        gap = age - age[member]
        named = (resident_first[member] == index) | (resident_second[member] == index)
        same_unit = unit[member] == unit
        known_child = parent_of_filer & (tax_unit[member] == tax_unit) & filer[member]
        grown = same_unit & linked[member] & (gap >= 11) & ~known_child
        option = (
            (member >= 0)
            & (member != index)
            & ~named
            & ~(same_unit & child[member])
            & (open_slot[member] | (parent_1[member] == parent_2[member]))
            & (eligible[member] | (gap >= PARENT_AGE_GAP) | grown | known_child)
        )
        sibling = option & same_unit & eligible[member] & ~known_child
        return option, option & grown & ~sibling, sibling

    for member in household_member_indices(person):
        same_unit = (member >= 0) & (unit[member] == unit)
        in_family = child[member] & same_unit
        named = (first[member] == index) | (second[member] == index)
        linked_outside |= same_unit & eligible[member] & ~in_family & named
        option, grown, sibling = outside_option(member)
        possible_grown += grown
        possible_sibling += sibling
        outside += option
        available += in_family & open_slot[member] & ~named & (member != index)

    # An adult whose count needs every option leaves no choice about
    # those slots. A child with two open slots can still take two parents.
    needs_all = (count > named_count) & (count == outside + available)
    if np.any(needs_all):
        slots = (parent_1 == 0).astype(int) + (parent_2 == 0)
        for member in household_member_indices(person):
            option, grown, sibling = outside_option(member)
            taken = person.household.sum(needs_all & option)
            reserved = option & ~needs_all & (taken == slots[member]) & (taken > 0)
            outside -= reserved
            possible_grown -= reserved & grown
            possible_sibling -= reserved & sibling
    # A possible link to a grown child or sibling does not displace
    # a parent already named by another eligible child in this unit.
    required = outside - where(linked_outside, possible_grown + possible_sibling, 0)
    return (
        (count > named_count)
        & (count > required)
        & (available > 0)
        & (count <= outside + available)
    )


class tx_ccs_work_requirement_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS work requirement eligible"
    documentation = (
        "Enter parent_1_id and parent_2_id for the child and for a parent "
        "living with a grandparent, using each parent's person_id. Without "
        "links ruling them out, grandparents who file still count. "
        "Named children count regardless of age. A count can identify a "
        "parent of a child in care even at a close age, including when "
        "another adult's count requires the last open slot outside care. "
        "When either generation could explain the count, an adult named "
        "by another eligible child still counts. Enter the missing parent "
        "ID on the grown parent or on the child in care to resolve this. "
        "Enter 0 care days for a child who isn't in care. "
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
        care_child = ccs_children_in_care(person, period)
        days = person("childcare_attending_days_per_month", year)
        # Eligibility inquiries can precede any reported attendance.
        care_child = where(
            person.spm_unit.any(care_child & (days > 0)),
            care_child,
            person("tx_ccs_eligible_child", period),
        )
        # A count can refer to a child whose care days were left out.
        reported = care_child & (days > 0)
        count_child = where(person.spm_unit.any(reported), reported, care_child)
        parents = np.concatenate((first[care_child], second[care_child]))
        # Siblings can name the same parent. Count their hours only once.
        linked = np.bincount(parents[parents >= 0], minlength=person.count) > 0
        eligible = person("tx_ccs_eligible_child", period)
        all_parents = np.concatenate((first[eligible], second[eligible]))
        linked_any = (
            np.bincount(all_parents[all_parents >= 0], minlength=person.count) > 0
        )
        excluded = ruled_out_for_all_children(
            person, year, care_child, first, second, linked
        )
        filer = ccs_head_or_spouse(person, year) & ~excluded
        known = filer | linked
        counted = (
            parent_by_count(person, period, count_child, linked, first, second)
            & ~excluded
            & ~known
        )
        # If several adults qualify, keep those named by eligible children.
        second_parent = (
            counted
            & (person.spm_unit.sum(known) == 1)
            & ((person.spm_unit.sum(counted) == 1) | linked_any)
        )
        is_parent = where(teen_family, teen_family_parent, known | second_parent)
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
