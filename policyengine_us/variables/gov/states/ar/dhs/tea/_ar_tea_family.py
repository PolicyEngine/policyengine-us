"""Who belongs to an Arkansas TEA family, from the relationships a run gives.

A parent id decides who a child's parent is. Without ids, the parents are the
adult head and spouse of the child's tax unit, and anyone in the SPM unit who has more
own children than their ids and their own return show. When both ids name people
who live elsewhere, the head and spouse are caretaker relatives, not parents.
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


def files_a_return(person, period):
    """Tax filers, and the oldest people on a return that shows no head.

    The model never infers that a minor heads a return, so a return with only
    minors has no head unless a run enters one.
    """
    year = period.this_year
    age = person("monthly_age", period)
    no_head = ~person.tax_unit.any(person("is_tax_unit_head", year))
    oldest = age == person.tax_unit.max(age)
    return person("is_tax_unit_head_or_spouse", year) | (no_head & oldest)


def shown_as_married(person, period):
    """Whether a filer's marriage shows, whatever their age.

    A two-person marital unit counts when both are filers, because a run without
    marital units puts everybody in one. Only a married person files separately.
    The federal parameters behind filing status are complete from 2015.
    """
    year = period.this_year
    filer = files_a_return(person, period)
    couple = (person.marital_unit.nb_persons() == 2) & (
        person.marital_unit.sum(filer) == 2
    )
    married = couple | person("is_tax_unit_spouse", year)
    if period.start.year >= 2015:
        status = person.tax_unit("filing_status", year)
        married = married | (status == status.possible_values.SEPARATE)
    return filer & married


def adult_filer(person, period, age_limit):
    """Tax filers who are adults, or minors who are married or approved heads."""
    adult = (person("monthly_age", period) >= age_limit) & person(
        "is_tax_unit_head_or_spouse", period.this_year
    )
    minor_head = files_a_return(person, period) & person(
        "ar_tea_minor_parent_is_head", period
    )
    return adult | minor_head | shown_as_married(person, period)


def outside_minor_parent_application(person, period):
    """People left out of an application for a minor parent and her child only."""
    applies = person("ar_tea_in_minor_parent_application", period)
    return person.spm_unit.any(applies) & ~applies


def lives_with_linked_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def parents_live_elsewhere(person, period):
    year = period.this_year
    both_named = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    return both_named & ~lives_with_linked_parent(person, period)


def has_child_not_shown(person, period):
    """Whether someone has own children that neither ids nor their return shows.

    A return shows a child as a related dependent younger than its filers.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    age = person("monthly_age", period)
    youngest_filer_age = person.tax_unit.min(np.where(filer, age, np.inf))
    shown = (
        ~filer
        & ~has_parent_ids(person, year)
        & person("is_related_to_head_or_spouse", year)
        & (age < youngest_filer_age)
    )
    others = count_in_shared_units(person, shown) - shown
    return unlinked_parent(person, year) & (
        person("own_children_in_household", year) > others
    )


def lives_with_parent_or_relative(person, period, age_limit):
    year = period.this_year
    without_ids = ~has_parent_ids(person, year)
    # A person is never their own caretaker, so each count leaves them out.
    filer = adult_filer(person, period, age_limit)
    on_return = filer | (unlinked_parent(person, year) & without_ids)
    with_relative = (
        ~person("is_tax_unit_head_or_spouse", year)
        & ~filer
        & person("is_related_to_head_or_spouse", year)
        & (count_in_shared_units(person, on_return) > on_return)
    )
    # The relationship flag is about the return, so a parent who isn't on it
    # counts whatever the flag says.
    parent = has_child_not_shown(person, period)
    with_parent = without_ids & (person.spm_unit.sum(parent) > parent)
    return lives_with_linked_parent(person, period) | with_relative | with_parent


def linked_to_filer(person, period, filer):
    """Whether ids make a person the parent or child of a filer on their return."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        same_return = (
            (parent >= 0) & (tax_unit[parent] == tax_unit) & filer & filer[parent]
        )
        linked |= same_return
        linked[parent[same_return]] = True
    return linked


def parent_or_stepparent(person, period, age_limit):
    """Parents and stepparents of a qualifying child."""
    year = period.this_year
    child = person("ar_tea_qualifying_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    without_ids = child & ~has_parent_ids(person, year)
    presumed_children = (
        child
        & person("is_related_to_head_or_spouse", year)
        & ~lives_with_linked_parent(person, period)
        & ~parents_live_elsewhere(person, period)
    )
    parent = (
        is_parent_of_any(person, year, child)
        | (
            has_child_not_shown(person, period)
            & (person.spm_unit.sum(without_ids) > without_ids)
        )
        | (
            adult_filer(person, period, age_limit)
            & (count_in_shared_units(person, presumed_children) > 0)
        )
    )
    # The model can pair a parent with their own parent or grown child on a
    # return. Ids that link the two show they are not a couple.
    spouse = (
        person.marital_unit.any(parent) | (filer & person.tax_unit.any(parent & filer))
    ) & ~linked_to_filer(person, period, filer)
    return parent | spouse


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
