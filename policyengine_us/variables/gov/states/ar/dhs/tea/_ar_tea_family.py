"""Who belongs to an Arkansas TEA family, from the relationships a run gives.

A parent id decides who a child's parent is. Without ids, the head and spouse of
the child's tax unit are taken to be the parents. When both ids name people who
live elsewhere, the head and spouse are caretaker relatives, not parents.
"""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_any,
    unlinked_parent,
)


def receives_ssi(person, period):
    return person("receives_ssi", period) | (person("ssi", period) > 0)


def under_age_limit(person, period, age_limit):
    age = person("monthly_age", period)
    return (age >= 0) & (age < age_limit)


def count_in_shared_units(person, mask):
    """Count the flagged people who share each person's tax unit and SPM unit."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    key = tax_unit.astype(np.int64) * (spm_unit.max(initial=0) + 1) + spm_unit
    _, group = np.unique(key, return_inverse=True)
    return np.bincount(group, weights=mask)[group]


def adult_filer(person, period, age_limit):
    adult = person("monthly_age", period) >= age_limit
    return adult & person("is_tax_unit_head_or_spouse", period.this_year)


def lives_with_linked_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def parents_live_elsewhere(person, period):
    year = period.this_year
    both_named = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    return both_named & ~lives_with_linked_parent(person, period)


def lives_with_parent_or_relative(person, period, age_limit):
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    unlinked = unlinked_parent(person, year) & ~has_parent_ids(person, year)
    caretaker = adult_filer(person, period, age_limit) | unlinked
    # A person is never their own caretaker.
    others = count_in_shared_units(person, caretaker) - caretaker
    with_relative = ~filer & person("is_related_to_head_or_spouse", year) & (others > 0)
    return lives_with_linked_parent(person, period) | with_relative


def parent_or_stepparent(person, period, age_limit):
    """Parents and stepparents of a qualifying child."""
    year = period.this_year
    child = person("ar_tea_qualifying_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    known = is_parent_of_any(person, year, child)
    stepparent = person.marital_unit.any(known) | (
        filer & person.tax_unit.any(known & filer)
    )
    presumed_children = (
        child
        & ~lives_with_linked_parent(person, period)
        & ~parents_live_elsewhere(person, period)
    )
    presumed = adult_filer(person, period, age_limit) & (
        count_in_shared_units(person, presumed_children) > 0
    )
    return known | stepparent | presumed


def caretaker_relative(person, period, age_limit, can_join):
    """The one nonparent relative who can join: the head, or else the spouse."""
    child = person("ar_tea_qualifying_child", period)
    in_care = child & parents_live_elsewhere(person, period)
    candidate = (
        can_join
        & adult_filer(person, period, age_limit)
        & (count_in_shared_units(person, in_care) > 0)
    )
    head = candidate & person("is_tax_unit_head", period.this_year)
    return head | (candidate & (count_in_shared_units(person, head) == 0))
