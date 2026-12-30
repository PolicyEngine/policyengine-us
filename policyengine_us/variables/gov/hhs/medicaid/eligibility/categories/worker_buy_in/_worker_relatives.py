"""Utah MWI §462-1 A and Wisconsin MAPP §26.4.2 income groups."""

import numpy as np

from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    _shares_parent_id,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    unlinked_parent,
)


def worker_relative_count(person, period, parameters, state, spouse):
    year = period.this_year
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.UT
    age = person("monthly_age", period)
    minor = age < p.minor_age
    student = person("is_full_time_student", year) & (age < p.student_age_limit)
    young = minor | student
    excluded = person("ut_medicaid_worker_hcb_waiver", period)
    dependent = person("wi_medicaid_worker_dependent_child", period)
    first, second = co_resident_parent_indices(person, year)
    one, two = person("parent_1_id", year), person("parent_2_id", year)
    unlinked = ~has_parent_ids(person, year) & young
    adults = unlinked_parent(person, year)
    family = person.family.reference_entity.members_entity_id
    own = np.arange(person.count)
    size = np.ones(person.count, dtype=int)
    for member in household_member_indices(person):
        same = family == family[member]
        child = (first[member] == own) | (second[member] == own)
        child |= same & adults & unlinked[member]
        spouse_child = (spouse >= 0) & (
            (first[member] == spouse) | (second[member] == spouse)
        )
        parent = (first == member) | (second == member)
        parent |= same & unlinked & adults[member]
        sibling = _shares_parent_id(one, two, member)
        sibling |= same & unlinked & unlinked[member]
        partner = member == spouse
        # Wisconsin excludes stepchildren. Utah counts the spouse's
        # children and, for a minor, the parents and young siblings.
        wisconsin = partner | (child & dependent[member])
        utah = partner | (young[member] & (child | spouse_child))
        utah |= minor & (parent | (young[member] & sibling))
        relative = np.where(state == "WI", wisconsin, utah & ~excluded[member])
        size += (member >= 0) & (member != own) & relative
    return size


def alaska_children(person, period, spouse):
    """7 AAC 100.426(b),(g). Include children of either spouse once."""
    year = period.this_year
    dependent = person("ak_medicaid_worker_dependent_child", period)
    first, second = co_resident_parent_indices(person, year)
    unlinked = ~has_parent_ids(person, year)
    adult = unlinked_parent(person, year)
    family = person.family.reference_entity.members_entity_id
    own = np.arange(person.count)
    for member in household_member_indices(person):
        child = (first[member] == own) | (second[member] == own)
        child |= (spouse >= 0) & (
            (first[member] == spouse) | (second[member] == spouse)
        )
        child |= (family == family[member]) & adult & unlinked[member]
        distinct = (member >= 0) & (member != own) & (member != spouse)
        yield member, distinct & child & dependent[member]
