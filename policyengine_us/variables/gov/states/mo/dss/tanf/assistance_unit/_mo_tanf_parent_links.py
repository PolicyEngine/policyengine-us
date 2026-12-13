import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def parent_override(person, year):
    name = "mo_tanf_is_parent_of_dependent_child"
    simulation = person.simulation
    holder = simulation.get_holder(name)
    if year in holder.get_input_periods(simulation.branch_name):
        return person(name, year)
    return None


def verified_parent_indices(person, year):
    """Find established biological or adoptive parents in the child's home."""
    first, second = co_resident_parent_indices(person, year)
    override = parent_override(person, year)
    if override is not None:
        return np.where(override[first], first, -1), np.where(
            override[second], second, -1
        )

    verified_first = person("mo_tanf_parent_1_is_verified", year)
    verified_second = person("mo_tanf_parent_2_is_verified", year)
    # The shared resolver returns a repeated ID in the first slot only.
    repeated = person("parent_1_id", year) == person("parent_2_id", year)
    return (
        np.where(verified_first | (repeated & verified_second), first, -1),
        np.where(verified_second, second, -1),
    )


def linked_parents(person, year, children, *, same_spm_unit=False):
    """Identify each established parent of a child in the given selection."""
    parents = np.zeros(person.count, dtype=bool)
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    for parent in verified_parent_indices(person, year):
        relevant = children & (parent >= 0)
        if same_spm_unit:
            relevant &= spm_unit[parent] == spm_unit
        parents[parent[relevant]] = True
    return parents


def inferred_parents(person, year, children):
    """Use the age-gap proxy within a tax unit for children with unknown IDs."""
    unknown = children & ~has_parent_ids(person, year)
    age = person("age", year)
    youngest = person.tax_unit.min(np.where(unknown, age, np.inf))
    oldest = person.tax_unit.max(np.where(unknown, age, -np.inf))
    return person("is_parent", year) & (age - youngest >= 12) & (age - oldest <= 50)


def tax_unit_parent_paths(person, period, dependent_child):
    """Return the unknown-ID and explicit annual input paths within a tax unit."""
    year = period.this_year
    unknown_child = person.tax_unit.any(dependent_child & ~has_parent_ids(person, year))
    override = parent_override(person, year)
    if override is not None:
        return unknown_child, override & person.tax_unit.any(dependent_child)

    # Keep the January inference for unknown IDs. Verified links use the
    # dependent-child flags from the month being calculated.
    january_children = person("mo_tanf_dependent_child", year.first_month)
    return unknown_child, unknown_child & inferred_parents(
        person, year, january_children
    )
