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
