from policyengine_us.variables.household.demographic.person._parent_links import (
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


def is_parent_of(person, year, children):
    """Whether any of the selected children is each person's child."""
    without_ids = children & ~has_parent_ids(person, year)
    return (linked_child_count(person, year, children) > 0) | (
        presumed_parent(person, year) & person.tax_unit.any(without_ids)
    )
