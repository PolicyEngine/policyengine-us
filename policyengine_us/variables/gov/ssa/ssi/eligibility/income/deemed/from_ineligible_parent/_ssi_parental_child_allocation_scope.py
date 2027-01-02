"""Relationship scope for allocations deducted before parental income deeming."""

import numpy as np

from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_has_parent_ids,
    household_member_indices,
    unlinked_parent,
)


def _allocation_parent_rows(person, period, own, first, second, unlinked, left=None):
    """Resolve the co-resident parents and their spouses for allocation scope.

    ``own`` holds the rows of the people to resolve; the result has one line
    for each. Parent ids take precedence. Without ids, only unlinked parents
    enter the tax-unit proxy, together with their co-resident spouses, as in
    the existing SSI resource-deeming relationship contract. ``left`` marks
    the stepparents who live apart; they are nobody's spouse here.
    """
    linked = has_parent_ids(person, period)[own]
    spouse = _ssi_spouse_index(person, period)
    if left is not None:
        spouse = np.where((spouse >= 0) & left[np.maximum(spouse, 0)], -1, spouse)
    first, second = first[own], second[own]
    first_spouse = np.where(first >= 0, spouse[np.maximum(first, 0)], -1)
    second_spouse = np.where(second >= 0, spouse[np.maximum(second, 0)], -1)
    named = np.column_stack((first, second, first_spouse, second_spouse))
    rows = [np.where(linked[:, None], named, -1)]

    parent_or_spouse = unlinked | ((spouse >= 0) & unlinked[np.maximum(spouse, 0)])
    households = person.household.reference_entity.members_entity_id
    tax_units = person.tax_unit.reference_entity.members_entity_id
    for members in group_member_indices(person.tax_unit):
        member = members[own]
        safe = np.maximum(member, 0)
        selected = (
            ~linked
            & (member >= 0)
            & (households[safe] == households[own])
            & parent_or_spouse[safe]
        )
        rows.append(np.where(selected, member, -1)[:, None])
        # A parent's spouse can file in a different tax unit.
        partner = np.where(selected, spouse[safe], -1)
        outside = (partner >= 0) & (tax_units[np.maximum(partner, 0)] != tax_units[own])
        rows.append(np.where(outside, partner, -1)[:, None])
    return np.column_stack(rows)


def ssi_parental_child_allocation_total(
    person, period, recipients, allocations=None, left=None
):
    """Allocations for relevant children who live with this recipient.

    20 CFR 416.1165(b) limits allocations to ineligible children in the
    household. Parent ids identify a child of this person or their parents
    and parents' spouses; the unlinked-parent tax-unit proxy applies only
    where the parent-link contract permits it. A recipient never receives
    an allocation from the same pool of income they share.

    Medicaid callers can supply allocations after applying their state's
    child definition, while retaining the same relationship scope.
    ``left`` marks stepparents who live apart this month. Their own children
    are taken to have left the household with them.

    The result is zero for everyone who is not a recipient. Few people are,
    so only their rows are resolved, and none when there is no recipient.
    """
    total = np.zeros(person.count)
    own = np.flatnonzero(recipients)
    if not own.size:
        return total
    # The parent ids and the relationships they establish are annual.
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    unlinked = unlinked_parent(person, year)
    parents = _allocation_parent_rows(person, year, own, first, second, unlinked, left)
    relatives = np.column_stack((own, parents))
    present = relatives >= 0
    safe_relatives = np.maximum(relatives, 0)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    relative_tax_units = np.where(present, tax_unit[safe_relatives], -1)
    may_presume = ~household_has_parent_ids(person, year)[own] | np.any(
        present & unlinked[safe_relatives], axis=1
    )
    linked = has_parent_ids(person, year)
    if allocations is None:
        allocations = person("ssi_ineligible_child_allocation_monthly", period)
    for members in household_member_indices(person):
        child = members[own]
        safe = np.maximum(child, 0)
        named = np.any(
            present
            & (
                (relatives == first[safe][:, None])
                | (relatives == second[safe][:, None])
            ),
            axis=1,
        )
        presumed = may_presume & np.any(
            present & (relative_tax_units == tax_unit[safe][:, None]), axis=1
        )
        is_parent = np.any(parents == child[:, None], axis=1)
        counts = (
            (child >= 0)
            & (child != own)
            & ~is_parent
            & ~recipients[safe]
            & np.where(linked[safe], named, presumed)
        )
        total[own] += np.where(counts, allocations[safe], 0)
    return total
