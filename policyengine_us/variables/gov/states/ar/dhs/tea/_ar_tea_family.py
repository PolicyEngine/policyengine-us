"""Who belongs to an Arkansas TEA family, from the relationships a run gives.

A parent id decides who a child's parent is. Without ids, the parents are the
adult head and spouse of the child's tax unit, and anyone in the SPM unit who has more
own children than their ids and their own return show. When one id is left out,
someone who reports an own child whom nothing else shows is the other parent. When
both ids name people who live elsewhere, the head and spouse are caretaker
relatives, not parents.
"""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_any,
    linked_child_count,
    unlinked_parent,
)


def receives_ssi(person, period):
    return person("receives_ssi", period) | (person("ssi", period) > 0)


def under_age_limit(person, period, age_limit):
    age = person("age_in_month", period)
    return (age >= 0) & (age < age_limit)


def count_in_shared_units(person, mask):
    """Count the flagged people who share each person's tax unit and SPM unit."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    key = tax_unit.astype(np.int64) * (spm_unit.max(initial=0) + 1) + spm_unit
    _, group = np.unique(key, return_inverse=True)
    return np.bincount(group, weights=mask)[group]


def files_a_return(person, period, couple):
    """Tax filers, and those a return with only minors leaves unmarked.

    The model never infers that a minor heads a return. Without a head, the
    oldest person who isn't marked as the spouse files. So does the other half
    of a filer's couple on the same return.
    """
    year = period.this_year
    age = person("age_in_month", period)
    other = ~person("is_tax_unit_spouse", year)
    oldest = other & (age == person.tax_unit.max(np.where(other, age, -np.inf)))
    files = person("is_tax_unit_head_or_spouse", year) | (
        without_head(person, year) & oldest
    )
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    same_return = person.marital_unit.min(tax_unit) == person.marital_unit.max(tax_unit)
    return files | (couple & same_return & person.marital_unit.any(files))


def without_head(person, year):
    return ~person.tax_unit.any(person("is_tax_unit_head", year))


def in_couple(person, period, age_limit):
    """Members of a two-person marital unit who aren't a parent and child.

    Ids can show that. So can ages: a minor who is at most half as old as the
    other member is a child, not a spouse.
    """
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        linked |= (parent >= 0) & (marital_unit[parent] == marital_unit)
    age = person("age_in_month", period)
    younger = person.marital_unit.min(age)
    child = (younger < age_limit) & (2 * younger <= person.marital_unit.max(age))
    pair = person.marital_unit.nb_persons() == 2
    return pair & ~child & ~person.marital_unit.any(linked)


def married_filer(person, period, age_limit):
    """Tax filers whose marriage shows, whatever their age.

    A couple shows in a two-person marital unit or as a return with a marked
    spouse, and both halves count. Only a married person files separately. The
    federal parameters behind filing status are complete from 2015.
    """
    year = period.this_year
    couple = in_couple(person, period, age_limit)
    files = files_a_return(person, period, couple)
    married = couple | person.tax_unit.any(person("is_tax_unit_spouse", year))
    if period.start.year >= 2015:
        status = person.tax_unit("filing_status", year)
        married = married | (status == status.possible_values.SEPARATE)
    return files & married


def adult_filer(person, period, age_limit):
    """Tax filers who are adults, or minors who are married or approved heads."""
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = filer & (person("age_in_month", period) >= age_limit)
    approved = person("ar_tea_minor_parent_is_head", period)
    minor_head = approved & (filer | without_head(person, year))
    return adult | minor_head | married_filer(person, period, age_limit)


def minor_applicant(person, period):
    """The parent in an application for a minor parent and her child only.

    She is the oldest person entered in it.
    """
    applies = person("ar_tea_in_minor_parent_application", period)
    age = person("age_in_month", period)
    return applies & (age == person.spm_unit.max(np.where(applies, age, -np.inf)))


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
    age = person("age_in_month", period)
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


def has_one_parent_id(person, year):
    return (person("parent_1_id", year) != 0) ^ (person("parent_2_id", year) != 0)


def has_child_with_one_parent_id(person, period, p):
    """Whether someone's own child must be one whose ids name only one parent.

    The other own children they may have are the ones whose ids name them and,
    among people at least p.parent_child_age_difference years younger, the
    ones without ids and the adults with one id whom a minor's id names. That
    keeps out a grandparent whose own child is the child's parent. It also
    keeps out a second parent who is that much older than the child's linked
    parent, because the entries are the same.
    """
    year = period.this_year
    age = person("age_in_month", period)
    minor = under_age_limit(person, period, p.child_age_limit)
    # A minor with one id is a child to match, even if she is a parent herself.
    # The first count has everybody whose id names the person.
    named_parent = np.maximum(*co_resident_parent_indices(person, period))
    # An adult whose one id names nobody in the home can be anybody's own child.
    adult_child = (
        has_one_parent_id(person, year)
        & ~minor
        & ((linked_child_count(person, year, minor) > 0) | (named_parent < 0))
    )
    possible_child = ~has_parent_ids(person, year) | adult_child
    others = linked_child_count(person, year)
    for member in household_member_indices(person):
        others = others + (
            (member >= 0)
            & possible_child[member]
            & (named_parent[member] != np.arange(person.count))
            & (age - age[member] >= p.parent_child_age_difference)
        )
    return has_child_not_shown(person, period) & (
        person("own_children_in_household", year) > others
    )


def lives_with_parent_or_relative(person, period, p):
    year = period.this_year
    without_ids = ~has_parent_ids(person, year)
    # A person is never their own caretaker, so each count leaves them out.
    filer = adult_filer(person, period, p.child_age_limit)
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
    other_parent = has_child_with_one_parent_id(person, period, p)
    with_other_parent = has_one_parent_id(person, year) & (
        person.spm_unit.sum(other_parent) > other_parent
    )
    # An application for a minor parent and her child says whose child it is.
    applies = person("ar_tea_in_minor_parent_application", period)
    in_application = applies & ~minor_applicant(person, period)
    return (
        lives_with_linked_parent(person, period)
        | with_relative
        | with_parent
        | with_other_parent
        | in_application
    )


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


def parent_or_stepparent(person, period, p):
    """Parents and stepparents of a qualifying child."""
    year = period.this_year
    age_limit = p.child_age_limit
    child = person("ar_tea_qualifying_child", period)
    filer = person("is_tax_unit_head_or_spouse", year)
    without_ids = child & ~has_parent_ids(person, year)
    one_id = child & has_one_parent_id(person, year)
    presumed_children = (
        child
        & person("is_related_to_head_or_spouse", year)
        & ~lives_with_linked_parent(person, period)
        & ~parents_live_elsewhere(person, period)
    )
    # Ids can show that an adult on the return is another filer's child. If they
    # report no child and are less than age_limit years older than the youngest
    # one, they are a grown sibling.
    age = person("age_in_month", period)
    youngest = person.tax_unit.min(np.where(presumed_children, age, np.inf))
    grown_sibling = (
        linked_to_filer(person, period, filer)
        & ~person("is_parent", year)
        & (age - youngest < age_limit)
    )
    parent = (
        is_parent_of_any(person, year, child)
        | (
            has_child_not_shown(person, period)
            & (person.spm_unit.sum(without_ids) > without_ids)
        )
        | (
            has_child_with_one_parent_id(person, period, p)
            & (person.spm_unit.sum(one_id) > one_id)
        )
        | (
            adult_filer(person, period, age_limit)
            & ~grown_sibling
            & (count_in_shared_units(person, presumed_children) > 0)
        )
        | (
            minor_applicant(person, period)
            & person.spm_unit.any(child & ~minor_applicant(person, period))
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
