"""Whose own income Georgia TANF adds to the sources in the shared lists."""

import numpy as np

from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    YOUNGEST_PARENT_AGE,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)

ADULT_AGE = 18
# Model assumption: a filer at least this many years older than a child may be
# a grandparent who raises the child.
GRANDPARENT_AGE_GAP = 45


def _younger_adults(person, year, group):
    """Yield the adults of a group who are a generation younger, as rows and a mask.

    A spouse isn't one of them. Compare ages, because an ``is_adult`` entry in
    one home sets it to false for everybody else.
    """
    age = person("age", year)
    couple = person.marital_unit.reference_entity.members_entity_id
    for row in group_member_indices(group):
        apart = (age - age[row] >= YOUNGEST_PARENT_AGE) & (couple[row] != couple)
        yield row, (row >= 0) & (age[row] >= ADULT_AGE) & apart


def _presumed_parent(person, year, child):
    """Filers who stand in as the parent of a child without parent IDs.

    Another adult on the return may be the child's parent and the filer the
    grandparent, or the filer may be a grandparent who raises the child.
    Section 1205 leaves a grandparent out beside a parent and lets one without
    a parent in the home stay out, so neither filer stands in.
    """
    age = person("age", year)
    # The oldest adult on the return a generation younger.
    younger = np.full(person.count, -np.inf)
    for row, found in _younger_adults(person, year, person.tax_unit):
        younger = np.where(found, np.maximum(younger, age[row]), younger)
    unlinked = child & ~has_parent_ids(person, year)
    stands_in = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.tax_unit):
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
    # An own-child count may refer to grown children: to those whose IDs name
    # the person, and to younger adults whose IDs name nobody in the home.
    first, second = co_resident_parent_indices(person, year)
    may_be_own = ~child & (first < 0) & (second < 0)
    grown = linked_child_count(person, year, ~child)
    for row, younger in _younger_adults(person, year, person.household):
        grown = grown + (younger & may_be_own[row])
    count = person("own_children_in_household", year)
    counted = count > grown
    # A reported parent comes before a filer who only might be one. A filer
    # stands in if the adults' counts leave a child without IDs over.
    grown_up = person("age", year) >= ADULT_AGE
    reported = person.spm_unit.sum(count * (counted & grown_up))
    unlinked = child & ~has_parent_ids(person, year)
    left_over = person.spm_unit.sum(unlinked) > reported
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | counted
        | (left_over & _presumed_parent(person, year, child))
    )
    return parent | (adult & person.marital_unit.any(parent))
