"""Michigan Group 2 fiscal groups and income allocation, BEM 211 and 536."""

import numpy as np

from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def fiscal_group(person, period, p):
    year = period.this_year
    spouse = medicaid_established_spouse_indices(person, year)
    # BEM 211 pp. 4, 8-9. A married minor or someone 18–20 can still
    # qualify under BEM 132, but has an adult fiscal group.
    minor = (person("monthly_age", period) < p.fiscal_child_age) & (spouse < 0)
    first, second = co_resident_parent_indices(person, year)
    # When no parent is reported, use co-resident tax filers as proxies.
    unknown = (
        minor & ~has_parent_ids(person, year) & person("is_tax_unit_dependent", year)
    )
    if unknown.any():
        unit = person.tax_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year)
        for member in household_member_indices(person):
            matches = (
                unknown
                & (member >= 0)
                & (member != np.arange(person.count))
                & filer[member]
                & (unit[member] == unit)
            )
            second = np.where(matches & (first >= 0), member, second)
            first = np.where(matches & (first < 0), member, first)
    return spouse, np.where(minor, first, -1), np.where(minor, second, -1)


def fiscal_total(person, period, parameters, amounts, *, income=False):
    p = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.MI
    spouse, first, second = fiscal_group(person, period, p)
    if not income:
        total = amounts.copy()
        for member in (spouse, first, second):
            total += np.where(member >= 0, amounts[member], 0)
        return total

    # BEM 536 steps 11–13. Each worker supports themselves, their
    # spouse and every unmarried minor child living in the home.
    parents = np.concatenate([first, second])
    children = np.bincount(parents[parents >= 0], minlength=person.count)
    married = spouse >= 0
    share = amounts / (p.own_shares + married + children)
    # An adult keeps their own shares, plus their spouse's share of
    # their income. The spouse contributes the same fraction.
    total = (p.own_shares + married) * share
    total += np.where(married, (p.own_shares + 1) * share[spouse], 0)
    # Each parent contributes the parent's shares and the child's
    # share. Add a share only when both parents are married to each other.
    together = (first >= 0) & (second >= 0) & (spouse[first] == second)
    for parent in (first, second):
        total += np.where(parent >= 0, (p.own_shares + 1 + together) * share[parent], 0)
    return total


def protected_income(person, period, parameters, p, size, listed):
    policy = parameters(period)
    areas = policy.gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income.mi.shelter_areas
    county = person.household("county_str", period.this_year)
    area = person("mi_medicaid_ltss_shelter_area", period)
    amount = listed(p.standard, size, p.increment)
    # The LTSS area defaults to I. Use RFT 200 for a known county,
    # retaining a reported nondefault area for applicants without one.
    for i, key in enumerate(area.possible_values, 1):
        if i > 1:
            amount = np.where(
                area == key, listed(p["area_" + str(i)], size, p.increment), amount
            )
    for i, code in enumerate(("I", "II", "III", "IV", "V", "VI"), 1):
        table = p.standard if i == 1 else p["area_" + str(i)]
        amount = np.where(
            np.isin(county, areas[code].counties),
            listed(table, size, p.increment),
            amount,
        )

    # MCL 400.106(1)(b)(iii) sets a floor for every family size.
    fip = policy.gov.states.mi.mdhhs.fip.payment_standard
    floor = (
        fip.base.calc(size)
        + np.maximum(size - fip.max_household_size, 0) * fip.additional
    )
    return np.maximum(amount, floor)
