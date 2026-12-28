import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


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


def is_second_parent_of(person, year, children):
    """Whether each person must be a selected child's unnamed second parent.

    The child is reported to live with both parents, but the ids, child counts
    and tax roles show only one. The only other adult in the SPM unit is then
    the second. With two such adults it stays open who that is.
    """
    known = np.zeros(person.count, dtype=int)
    parent = np.full(person.count, -1)
    for row, is_parent in child_parents(person, year):
        known = known + is_parent
        parent = np.where(is_parent, row, parent)
    both_home = person("ga_tanf_lives_with_both_parents", year)
    # Someone who lives with both of their own parents is a child here.
    other = person("is_adult", year) & ~both_home
    other_row = other * np.arange(person.count)
    others = person.spm_unit.sum(other) - other[parent]
    second = person.spm_unit.sum(other_row) - other_row[parent]
    found = children & both_home & (known == 1) & (others == 1)
    result = np.zeros(person.count, dtype=bool)
    result[second[found].astype(int)] = True
    # Someone whose own ids name a parent in the home is a child here too.
    first_id, second_id = co_resident_parent_indices(person, year)
    return result & (first_id < 0) & (second_id < 0)
