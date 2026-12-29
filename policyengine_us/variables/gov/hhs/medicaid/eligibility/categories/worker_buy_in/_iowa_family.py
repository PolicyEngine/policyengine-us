"""Iowa MEPD income unit under 441 IAC 75.6(6)"d"."""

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


def iowa_family_members(person, period, parameters, spouse):
    """Yield each qualifying co-resident once for family size and income."""
    year = period.this_year
    p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.IA
    minor = (person("monthly_age", period) < p.minor_age) & (spouse < 0)
    first, second = co_resident_parent_indices(person, year)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    family = person.family.reference_entity.members_entity_id
    unlinked = minor & ~has_parent_ids(person, year)
    parents = unlinked_parent(person, year)
    own = np.arange(person.count)
    for member in household_member_indices(person):
        same_family = family == family[member]
        parent = (first == member) | (second == member)
        child = (first[member] == own) | (second[member] == own)
        spouse_child = (spouse >= 0) & (
            (first[member] == spouse) | (second[member] == spouse)
        )
        # A common parent can live elsewhere. Use the family proxy only
        # for missing relationships, never to override named parents.
        sibling = _shares_parent_id(parent_1, parent_2, member)
        parent |= same_family & unlinked & parents[member]
        child |= same_family & parents & unlinked[member]
        spouse_child |= same_family & (spouse >= 0) & parents[spouse] & unlinked[member]
        sibling |= same_family & unlinked & unlinked[member]
        relative = np.where(
            minor,
            parent | child | (minor[member] & sibling),
            (member == spouse) | (minor[member] & (child | spouse_child)),
        )
        included = (member >= 0) & ((member == own) | relative)
        yield member, included
