"""Whose own income Georgia TANF adds to the sources in the shared lists."""

import numpy as np

from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    YOUNGEST_PARENT_AGE,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)

# Model assumption: a filer at least this many years older than a child may be
# a grandparent who raises the child.
GRANDPARENT_AGE_GAP = 45


def _presumed_parent(person, year, child):
    """Filers who stand in as the parent of a child without parent IDs.

    Another adult on the return may be the child's parent and the filer the
    grandparent, or the filer may be a grandparent who raises the child.
    Section 1205 leaves a grandparent out beside a parent and lets one without
    a parent in the home stay out, so neither filer stands in.
    """
    age = person("age", year)
    adult = person("is_adult", year)
    couple = person.marital_unit.reference_entity.members_entity_id
    rows = list(group_member_indices(person.tax_unit))
    # The oldest adult a generation younger, other than a spouse.
    younger = np.full(person.count, -np.inf)
    for row in rows:
        apart = (age - age[row] >= YOUNGEST_PARENT_AGE) & (couple[row] != couple)
        found = (row >= 0) & adult[row] & apart
        younger = np.where(found, np.maximum(younger, age[row]), younger)
    unlinked = child & ~has_parent_ids(person, year)
    stands_in = np.zeros(person.count, dtype=bool)
    for row in rows:
        no_other = younger - age[row] < YOUNGEST_PARENT_AGE
        near = age - age[row] < GRANDPARENT_AGE_GAP
        stands_in |= (row >= 0) & unlinked[row] & no_other & near
    return stands_in & person("is_tax_unit_head_or_spouse", year)


def is_parent_or_spouse(person, period):
    """Adults taken for a dependent child's parent, or for that parent's spouse."""
    year = period.this_year
    role = person("ga_tanf_is_child", period)
    child = role & person("ga_tanf_child_age_eligible", period)
    adult = ~role & ~person("is_grandparent_raising_grandchild", year)
    # A grandparent's own-child count may refer to a grown child.
    grown = linked_child_count(person, year, ~child)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > grown)
        | _presumed_parent(person, year, child)
    )
    return parent | (adult & person.marital_unit.any(parent))
