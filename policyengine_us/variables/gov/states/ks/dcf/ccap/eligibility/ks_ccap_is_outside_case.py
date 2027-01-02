from policyengine_core.periods import instant
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    possible_parent,
)

# Imputation assumptions, not statutory age limits. Use the same gap for
# possible partners as Oregon TANF and a narrower gap for dependent siblings.
COUPLE_AGE_GAP = 16
SIBLING_AGE_GAP = 15


class ks_ccap_is_outside_case(Variable):
    value_type = bool
    entity = Person
    label = "Outside the Kansas CCAP nuclear family"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410"

    def formula(person, period, parameters):
        # 2026 is the first modeled year for the 4410 family exclusions.
        if period.start < instant("2026-01-01"):
            return np.zeros(person.count, dtype=bool)

        return case_membership(person, period)


def case_membership(person, period, *, partners_only=False):
    """Identify excluded people, or just partners in an applicant couple."""
    year = period.this_year
    unit = person.spm_unit
    status = person("ks_ccap_caretaker_status", period)
    outside = status == status.possible_values.OUTSIDE_CASE
    age = each_age_in_month(person, period)
    child = (age < 18) | person("ks_ccap_eligible_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    tax = person.tax_unit.reference_entity.members_entity_id
    marital = person.marital_unit.reference_entity.members_entity_id
    units = unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    # Only a child in this case can identify a parent by ID or tax return.
    case_child = child & ~outside
    unlinked = case_child.copy()
    for parent in (first, second):
        here = case_child & (parent >= 0) & (units[parent] == units)
        named[parent[here]] = True
        unlinked &= ~here

    pupil = (age < 20) & (
        person("is_in_secondary_school", year) | person("is_in_k12_school", year)
    )
    capacity = person("ks_ccap_work_capacity", period)
    needs_help = (
        (age < 18)
        | pupil
        | person("is_disabled", year)
        | (capacity == capacity.possible_values.UNABLE)
    )
    # A minor or incapacitated parent may need another adult on the case.
    infer = unit.any(child) & ~unit.any(named & needs_help)
    primary = named | (status == status.possible_values.CARETAKER)
    if not partners_only:
        # A count can mean a grown child, so it brings no partner into the work test.
        primary |= ~child & (
            person("own_children_in_household", year) > linked_child_count(person, year)
        )
    for row in group_member_indices(unit):
        primary |= ~child & filer & (row >= 0) & (tax == tax[row]) & unlinked[row]
    if partners_only:
        # Somebody entered as outside the case brings no partner into it either.
        primary &= ~outside

    def spouse(row):
        return (marital == marital[row]) | (filer & filer[row] & (tax == tax[row]))

    applicant = primary.copy()
    for row in group_member_indices(unit):
        applicant |= (row >= 0) & primary[row] & spouse(row)

    # KEESM 4410 counts both the head and the unmarried partner
    # when either is an applicant.
    partner = person("is_unmarried_partner_of_household_head", year)
    head = person("is_household_head", year)
    # If two adults live here, nobody is entered as the head and the partner
    # entry is on one of them, the other one is the head.
    home = person.household
    grown_partner = ~child & partner
    two_adults = (home.sum(~child) == 2) & (home.sum(grown_partner) == 1)
    head = head | (two_adults & ~home.any(head) & ~child & ~partner)
    applicant |= ~child & head & unit.any(applicant & partner)
    # 4410 keeps a child's own parent in the family, whoever the caretaker
    # is. If a younger adult may be the parent of a child who names none,
    # the head's partner doesn't settle the family and nobody is left out.
    own_parent = (
        ~(child | applicant | partner)
        & possible_parent(person, year)
        & (age < unit.max(where(applicant, age, -1)))
    )
    settled = ~(unit.any(own_parent) & unit.any(unlinked))
    # The entered partner of an applicant who is the head belongs to it too.
    applicant |= ~child & partner & unit.any(applicant & head) & settled
    if partners_only:
        # 4410 counts a couple if one of the two is the child's caretaker. The
        # partner isn't tested if somebody else is the parent or the caretaker.
        return partner & applicant & ~unit.any(primary & ~head & ~partner)

    # Siblings may share an absent parent. Compare the IDs themselves.
    ids = (person("parent_1_id", year), person("parent_2_id", year))
    dependent = person("is_tax_unit_dependent", year)
    close_to_child = age < unit.max(where(child, age, -1)) + SIBLING_AGE_GAP
    candidate = ~child & ~applicant
    relative = candidate & (age >= unit.max(where(applicant, age, -1)) + COUPLE_AGE_GAP)
    for row in group_member_indices(unit):
        related = dependent & (tax == tax[row]) & close_to_child
        for mine in ids:
            related |= (mine != 0) & ((mine == ids[0][row]) | (mine == ids[1][row]))
        relative |= candidate & (row >= 0) & applicant[row] & related

    # Follow parent links in both directions and include relatives' spouses.
    index = np.arange(person.count)
    while True:
        known = applicant | relative
        for row in group_member_indices(unit):
            linked = (
                (first == row)
                | (second == row)
                | (first[row] == index)
                | (second[row] == index)
            )
            relative |= (
                candidate
                & (row >= 0)
                & ((known[row] & linked) | (relative[row] & spouse(row)))
            )
        if np.array_equal(known, applicant | relative):
            break

    # A relative heading the home may claim their own partner. Neither
    # belongs to the child's case. Keep independent filers as before.
    relative_partner = (
        candidate & partner & dependent & ~filer & person.tax_unit.any(head & relative)
    )
    relative |= relative_partner
    # An unexplained adult or an ambiguous partner prevents exclusions.
    unexplained = candidate & ~relative_partner & (partner | ~relative) & ~outside
    infer &= unit.any(applicant & ~partner & ~outside) & ~unit.any(unexplained)
    return outside | (infer & relative & ~pupil)
