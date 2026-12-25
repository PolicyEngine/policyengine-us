"""Alabama DHR Payment Manual § 3125-C, PDF pages 23–24."""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def income_for_unit(spm_unit, period, amounts):
    """Include members and deem parental income once per receiving unit."""
    person = spm_unit.members
    child = person("al_tanf_eligible_child", period)
    parent = person("is_parent", period.this_year)
    # Retain the standalone income test when there is no qualifying child.
    include = child | parent | ~person.spm_unit.any(child)
    income = spm_unit.sum(amounts * include)

    # Co-resident parents can be in another SPM unit. Deduplicate siblings
    # even when the same parent appears in different parent slots.
    unit = spm_unit.members_entity_id
    parents = np.concatenate(co_resident_parent_indices(person, period.this_year))
    destinations = np.tile(unit, 2)
    outside = np.tile(child, 2) & (parents >= 0) & (unit[parents] != destinations)
    if not np.any(outside):
        return income
    pairs = np.stack((destinations[outside], parents[outside]), axis=1)
    receiving, source = np.unique(pairs, axis=0).T
    return income + np.bincount(
        receiving, weights=amounts[source], minlength=spm_unit.count
    )
