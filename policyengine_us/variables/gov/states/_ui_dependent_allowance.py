"""Allocation of dependents' allowances between UI claimants."""

import numpy as np

from policyengine_us.model_api import max_, min_, where
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    tax_unit_parent_indices,
)


def filers(person, period):
    return person("is_tax_unit_head", period) | person("is_tax_unit_spouse", period)


def filers_share_marital_unit(person, period):
    """Whether a marital unit holds two filers, who are then spouses.

    Their children can stand in the same unit: some callers put the whole family
    into one.
    """
    return person.marital_unit.sum(filers(person, period)) == 2


def can_claim_shared_children(person, period):
    """A spouse can be a stepparent. Otherwise one possible child suffices."""
    dependent = person("is_tax_unit_dependent", period)
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    unknown_parent = (first == 0) | (second == 0) | (first == second)
    named = np.zeros(person.count, dtype=bool)
    for parent in tax_unit_parent_indices(person, period):
        named[parent[dependent & (parent >= 0)]] = True
    return (
        filers_share_marital_unit(person, period)
        | person.tax_unit.any(dependent & unknown_parent)
        | named
    )


def both_start_days_entered(person, period):
    """Whether no filer in the tax unit left the benefit year start day blank."""
    blank = person("unemployment_insurance_benefit_year_start_day", period) == 0
    return person.tax_unit.sum(filers(person, period) & blank) == 0


def weeks_without_other_filer(person, period, paid_weeks, waiting_weeks=0):
    """Return each filer's paid weeks in which the other filer isn't paid.

    If both filers entered a start day, the days place both claims in the year. A
    claim from last year goes on with the week that is open on January 1. The
    paid weeks begin after the waiting weeks that aren't over by then. Otherwise
    both claims are taken to start together, which gives the fewest such weeks.

    ``waiting_weeks`` is the number of unpaid weeks at the start of a claim.
    """
    tax_unit = person.tax_unit
    filer = filers(person, period)
    paid_weeks = where(filer, paid_weeks, 0)
    days = person("unemployment_insurance_benefit_year_start_day", period)
    dated = both_start_days_entered(person, period)
    elapsed = benefit_year_start_dates(days, period) - np.datetime64(period.start.date)
    # A claim from last year keeps its own weeks. The first one of this year is the
    # week that is open on January 1, which can have begun up to six days before.
    open_days = where(days < 0, -days % 7, 0)
    # Weeks of a claim that were over by January 1 count towards its waiting weeks.
    waiting = max_(waiting_weeks - max_(-days, 0) // 7, 0)
    begins = where(filer & dated, (elapsed.astype(int) - open_days) / 7 + waiting, 0)
    ends = begins + paid_weeks
    other_begins = tax_unit.sum(begins) - begins
    other_ends = tax_unit.sum(ends) - ends
    overlap = max_(min_(ends, other_ends) - max_(begins, other_begins), 0)
    # Benefits are paid by the week, so a week shared in part is shared.
    overlap = where(dated, np.ceil(np.round(overlap, 4)), overlap)
    return max_(paid_weeks - overlap, 0)


def names_spouse_of_filer(person, period, *, include_larger_units=False):
    """Return whether each person's parent ids name the other member of a
    filer's marital unit, who can file a separate return.
    """
    person_id = person("person_id", period)
    couple = person.marital_unit
    filer = filers(person, period)
    spouse_id = where(
        filer & (couple.nb_persons() == 2),
        couple.sum(person_id) - person_id,
        0,
    )
    if include_larger_units:
        # Children can share the unit. Only the two filers identify each other.
        spouse_id = where(
            filer & filers_share_marital_unit(person, period),
            couple.sum(where(filer, person_id, 0)) - person_id,
            spouse_id,
        )
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    named = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        member_spouse_id = where(member >= 0, spouse_id[np.maximum(member, 0)], 0)
        named |= (member_spouse_id != 0) & (
            (parent_1 == member_spouse_id) | (parent_2 == member_spouse_id)
        )
    return named


def parent_id_links(
    person, period, count_open_links=False, *, include_larger_units=False
):
    """Return whether each person's parent ids name a filer of their tax unit,
    and whether the ids show other parents.

    Parent ids name natural, adoptive and step parents, and 0 means unknown, so
    an id that names the head or spouse marks a child or stepchild of the couple.

    With ``count_open_links``, an id that names a filer's spouse on a separate
    return counts like a filer's. One id that names another member of the tax
    unit, such as the filer's partner, then leaves the second parent open,
    unless that member's own ids make them a filer's child, brother or sister.
    """
    head_or_spouse = filers(person, period)
    first, second = tax_unit_parent_indices(person, period)
    names_filer = np.where(first >= 0, head_or_spouse[first], False) | np.where(
        second >= 0, head_or_spouse[second], False
    )
    if count_open_links:
        names_filer = names_filer | names_spouse_of_filer(
            person, period, include_larger_units=include_larger_units
        )
    # Two different ids that name neither filer identify both parents. A
    # second id that repeats the first names no second parent.
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    both_parents_known = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    # A person who carries a parent id of the head or spouse shares that
    # parent, wherever the parent lives, so is a filer's sibling or
    # half-sibling.
    shares_filer_parent = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        safe = np.maximum(member, 0)
        filer = (member >= 0) & head_or_spouse[safe]
        for own_id in (parent_1, parent_2):
            shares_filer_parent |= (
                filer
                & (own_id != 0)
                & ((own_id == parent_1[safe]) | (own_id == parent_2[safe]))
            )
    # An id that names a tax-unit member other than the head or spouse places
    # the person's parent in the unit: a filer's child makes it the filers'
    # grandchild, a filer's sibling a niece or nephew.
    nonfiler = ~head_or_spouse
    if count_open_links:
        nonfiler = nonfiler & (names_filer | shares_filer_parent)
    names_nonfiler_member = np.where(first >= 0, nonfiler[first], False) | np.where(
        second >= 0, nonfiler[second], False
    )
    names_others = ~names_filer & (
        both_parents_known | shares_filer_parent | names_nonfiler_member
    )
    return names_filer, names_others
