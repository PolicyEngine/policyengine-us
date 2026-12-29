import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)

# Model assumption: a possible parent is at least 13 years older than the child.
YOUNGEST_PARENT_AGE = 13


def presumed_parent(person, year):
    """People who stand in as the parents of a child without parent IDs.

    Use reported parents on the child's return. With no parent information
    in the unit, the tax unit head and spouse stand in.
    """
    reported = person.spm_unit.any(person("is_parent", year))
    return unlinked_parent(person, year) | (
        ~reported & person("is_tax_unit_head_or_spouse", year)
    )


def child_parents(person, year):
    """Yield each child's parents in the SPM unit as rows and a mask.

    Parent IDs decide it. A child without IDs has the presumed parents on
    the child's tax return. The mask is false where a row is not a parent.
    """
    own_row = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    for row in co_resident_parent_indices(person, year):
        yield row, (row >= 0) & (unit[row] == unit)
    without_ids = ~has_parent_ids(person, year)
    presumed = presumed_parent(person, year)
    for row in group_member_indices(person.tax_unit):
        yield (
            row,
            without_ids
            & (row >= 0)
            & (row != own_row)
            & (unit[row] == unit)
            & presumed[row],
        )


def is_parent_of(person, year, children):
    """Whether any of the selected children is each person's child."""
    without_ids = children & ~has_parent_ids(person, year)
    return (linked_child_count(person, year, children) > 0) | (
        presumed_parent(person, year) & person.tax_unit.any(without_ids)
    )


def _second_parent_candidates(person, year):
    """Find the sole other adult and assess evidence about parentage.

    The child is reported to live with both parents, but the ids, child counts
    and tax roles show only one, an adult. The only other adult in the SPM
    unit may be the second. Return separate masks for a presumed parent
    and an adult ruled out by evidence of a teenage parent.
    """
    known = np.zeros(person.count, dtype=int)
    parent = np.full(person.count, -1)
    for row, is_parent in child_parents(person, year):
        known = known + is_parent
        parent = np.where(is_parent, row, parent)
    both_home = person("ga_tanf_lives_with_both_parents", year)
    # Someone who lives with both of their own parents is a child here.
    adult = person("is_adult", year)
    other = adult & ~both_home
    other_row = other * np.arange(person.count)
    others = person.spm_unit.sum(other) - other[parent]
    second = person.spm_unit.sum(other_row) - other_row[parent]
    found = both_home & (known == 1) & adult[parent] & (others == 1)
    second = np.where(found, second, -1).astype(int)
    if not np.any(found):
        return second, found, np.zeros(person.count, dtype=bool)
    # With adults a generation apart, one may be a grandparent. Even
    # with closer ages, a teenager filing separately may be the parent.
    # A child count can raise doubt without identifying a specific child.
    age = person("age", year)
    teenager = (age >= YOUNGEST_PARENT_AGE) & ~adult & ~both_home
    reported = person("own_children_in_household", year)
    remaining = reported - linked_child_count(person, year)
    has_own_child = reported > 0
    separate_filer = person("is_tax_unit_head", year) & (
        ~person("claimed_as_dependent_on_another_return", year) | has_own_child
    )
    adults_apart = np.abs(age[second] - age[parent]) >= YOUNGEST_PARENT_AGE
    first_id, second_id = co_resident_parent_indices(person, year)
    named = (first_id == parent) | (second_id == parent)
    # A count covers only children still available after named links.
    # Count across returns in the home, using the general 12-year proxy
    # for reported children. A full pair of IDs leaves no slot open.
    household = person.household.reference_entity.members_entity_id
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    available = ~adult & open_slot & (~has_parent_ids(person, year) | both_home)
    candidates = np.zeros(person.count, dtype=int)
    own_row = np.arange(person.count)
    for row in group_member_indices(person.household):
        candidates += (
            (row >= 0)
            & available[row]
            & (age - age[row] >= PARENT_AGE_GAP)
            & (first_id[row] != own_row)
            & (second_id[row] != own_row)
        )
    teen_reports = person.household.sum(teenager & (remaining > 0))
    complete = (remaining > 0) & (remaining == candidates)
    covers_child = named | (available & (age[parent] - age >= PARENT_AGE_GAP))
    covers_all = (
        complete[parent]
        & covers_child
        & (household[parent] == household)
        & (teen_reports == 0)
    )

    def sibling_of_child(row):
        linked = (first_id[row] == parent) | (second_id[row] == parent)
        counted = available[row] & (age[parent] - age[row] >= PARENT_AGE_GAP)
        return (named & linked) | (
            covers_all & (household[row] == household) & (linked | counted)
        )

    # A teenager on the known parent's return may be the child's mother or
    # father, and the known parent the grandparent, unless an id says otherwise.
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    may_be_grandparent = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.spm_unit):
        may_be_grandparent |= (
            (row >= 0)
            & teenager[row]
            & (age[row] - age >= YOUNGEST_PARENT_AGE)
            & (tax_unit[row] == tax_unit[parent])
            & ~named
            & ~sibling_of_child(row)
        )
    blocked = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.spm_unit):
        candidate = (row >= 0) & teenager[row] & ~sibling_of_child(row)
        # A separate filer's only remaining child can outweigh the age
        # assumption. Do not resolve competing reports by age alone.
        reported_parent = (
            candidate
            & separate_filer[row]
            & (household[row] == household)
            & (teen_reports == 1)
            & (remaining[row] == 1)
            & (candidates[row] == 1)
            & available
            & (age[row] - age >= PARENT_AGE_GAP)
            & ~has_own_child[second]
        )
        possible_parent = candidate & (age[row] - age >= YOUNGEST_PARENT_AGE)
        # The known parent's partner is no generation younger. If only the other
        # adult reports a child, the teenager does not raise a doubt.
        possible_partner = (age[parent] - age[row] < YOUNGEST_PARENT_AGE) & (
            has_own_child[row] | ~has_own_child[second]
        )
        doubt = possible_parent & (
            adults_apart
            | (separate_filer[row] & (may_be_grandparent | possible_partner))
        )
        # A grandparent reporting only one child cannot account for both
        # the teenager on that return and the baby. A larger incomplete
        # count leaves the other adult's membership unresolved.
        blocked |= reported_parent | (
            doubt
            & separate_filer[row]
            & may_be_grandparent
            & (remaining[parent] == 1)
            & ~has_own_child[second]
        )
        found &= ~(doubt | reported_parent)
    # Someone whose own ids name a parent in the home is a child here too.
    own_parent = (first_id >= 0) | (second_id >= 0)
    eligible = (second >= 0) & ~own_parent[second]
    return second, found & eligible, blocked & eligible


def unnamed_second_parent(person, year):
    second, found, _ = _second_parent_candidates(person, year)
    return second, found


def is_second_parent_of(person, year, children, *, include_blocked=False):
    """Select presumed parents, optionally including blocked adults for exclusion."""
    second, found, blocked = _second_parent_candidates(person, year)
    if include_blocked:
        found |= blocked
    result = np.zeros(person.count, dtype=bool)
    result[second[found & children]] = True
    return result
