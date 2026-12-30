"""Iowa's family-related Medicaid budget under 441 IAC 75.8(3)–(5)."""

import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def iowa_family_total(person, period, parameters, values, fallback):
    """Pool each child's co-resident parents, siblings and half siblings.

    An unrelated person under the same roof does not join the group.
    For an elective exclusion or prior diversion, report the verified
    group size, net income and resources instead.
    """
    year = period.this_year
    groups = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
    child = (person.household("state_code_str", year) == "IA") & (
        person("monthly_age", period) < groups.child.age_limit.IA
    )
    if not child.any():
        return fallback
    row = np.arange(person.count)
    parents = list(co_resident_parent_indices(person, year))
    # Use co-resident filers only if the dependent has no parent IDs.
    unknown = (
        child & ~has_parent_ids(person, year) & person("is_tax_unit_dependent", year)
    )
    if unknown.any():
        unit = person.tax_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year) & ~person(
            "is_tax_unit_dependent", year
        )
        for member in household_member_indices(person):
            match = unknown & (member >= 0) & filer[member] & (unit[member] == unit)
            parents.append(np.where(match, member, -1))

    # Give each linked family one index, independent of tax filing.
    # Siblings with a shared parent belong together. A parent appearing
    # in several links contributes only once to the household total.
    children, adults = [], []
    for parent in parents:
        pairs = child & (parent >= 0)
        children.append(row[pairs])
        adults.append(parent[pairs])
    children, adults = np.concatenate(children), np.concatenate(adults)
    if not len(children):
        return fallback
    group = row.copy()
    while np.any(group[children] != group[adults]):
        common = np.minimum(group[children], group[adults])
        np.minimum.at(group, children, common)
        np.minimum.at(group, adults, common)
    include = ~person("receives_ssi", period)
    amounts = np.bincount(group, weights=values * include, minlength=person.count)
    linked = np.zeros(person.count, dtype=bool)
    linked[children] = linked[adults] = True
    return np.where(linked & include, amounts[group], fallback)
