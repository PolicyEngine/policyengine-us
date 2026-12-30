"""Family budgets under 42 CFR 435.831 and state elections."""

import numpy as np
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._iowa_family import (
    iowa_family_total,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._michigan_family import (
    protected_income,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.va_medicaid_medically_needy_youth_status import (
    va_youth_budget,
)
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


def has_utah_parent_test(period, parameters):
    # Utah 345 applies the regular parent's monthly test when the
    # monthly rules are in force. Keep the annual proxy in older schedules.
    parent = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
    return (
        "deprivation" in parent
        and "ut_prior_months" in parent.deprivation
        and parent.deprivation.ut_prior_months > 0
    )


def schedules(person, period, parameters):
    """Only inspect jurisdictions present in this population."""
    states = person.household("state_code_str", period.this_year)
    family = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.family
    for code in np.unique(states):
        if code in family:
            yield code, states == code, family[code]


def family_total(person, period, parameters, values):
    # 42 CFR 435.602. Parent ids identify co-resident responsible parents.
    # In their absence use the existing family parent proxy. Sibling income
    # is never attributed to the applicant solely because they live together.
    year = period.this_year
    groups = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
    state = person.household("state_code_str", year)
    child = (person("monthly_age", period) < groups.child.age_limit[state]) | person(
        "is_medicaid_medically_needy_student", period
    )
    va = state == "VA"
    if va.any():
        youth, separate = va_youth_budget(person, period, parameters)
        child = child | (va & youth)
    spouse = medicaid_established_spouse_indices(person, year)
    # A married Tennessee applicant does not have a parental budget.
    child = child & ~((state == "TN") & (spouse >= 0))
    # Utah 404-5 B.3. A parent receiving SSI contributes neither
    # income nor resources to the child's or spouse's budget.
    own = values
    if (state == "UT").any():
        excluded = (state == "UT") & person("receives_ssi", period)
        values = np.where(excluded, 0, values)
    first, second = co_resident_parent_indices(person, year)
    parents = np.where(first >= 0, values[first], 0) + np.where(
        second >= 0, values[second], 0
    )
    head = unlinked_parent(person, year)
    proxy = person.family.sum(values * head) - values * head
    proxy = proxy - np.where((spouse >= 0) & head[spouse], values[spouse], 0)
    # With no reported parents, use the dependent's tax filers as a
    # fallback. A positive parent id always takes precedence.
    filer = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    without_proxy = ~person.family.any(head)
    fallback = person.tax_unit.sum(values * filer) - values * filer
    fallback = fallback - np.where((spouse >= 0) & filer[spouse], values[spouse], 0)
    proxy = np.where(without_proxy & dependent, fallback, proxy)
    parents = np.where(has_parent_ids(person, year), parents, proxy)
    total = own + np.where(spouse >= 0, values[spouse], 0) + np.where(child, parents, 0)
    if (state == "IA").any():
        total = iowa_family_total(person, period, parameters, values, total)
    if va.any():
        return np.where(va & separate, values, total)
    return total


def listed(schedule, size, increment=0):
    values = np.asarray(schedule, dtype=float)
    position = np.clip(size.astype(int), 1, len(values)) - 1
    return values[position] + np.maximum(size - len(values), 0) * increment


def standard(person, period, parameters, code, p, size):
    """Monthly equivalent. Keep full precision for six-month tables."""
    year = period.this_year
    ssi = parameters(period).gov.ssa.ssi.amount
    if code == "KS":
        return np.where(
            size == 1,
            ssi.individual,
            ssi.couple + np.maximum(size - 2, 0) * p.increment,
        )
    if code in ("WI", "ND", "DC", "MN", "RI"):
        count = np.maximum(size, 2) if code == "DC" else size
        lag = period.start.month < p.guideline_month
        poverty = (
            fpg(count, "CONTIGUOUS_US", period, parameters, year_lag=lag)
            / MONTHS_IN_YEAR
        )
        rate = p.poverty_rate
        if code == "DC":
            rate = np.where(size == 1, p.individual_rate * rate, rate)
        if code in ("WI", "RI"):
            if code == "RI":
                parent = person("is_medicaid_caretaker_of_dependent_child", year)
                rate = np.where(parent, p.parent_rate, rate)
            rate = np.where(person("is_pregnant", year), p.pregnancy_rate, rate)
        amount = poverty * rate
        if code == "ND":
            # The published schedule rounds each additional person separately.
            extra = np.maximum(size - p.table_size, 0)
            increment = (
                (
                    fpg(2, "CONTIGUOUS_US", period, parameters, year_lag=lag)
                    - fpg(1, "CONTIGUOUS_US", period, parameters, year_lag=lag)
                )
                * rate
                / MONTHS_IN_YEAR
            )
            return np.ceil(np.round(amount - extra * increment, 6)) + extra * np.ceil(
                increment
            )
        return np.round(amount, 2)
    extra = p.increment if "increment" in p else 0
    amount = listed(p.standard, size, extra)
    if code == "WA":
        return np.maximum(amount, ssi.individual)
    if code == "CA":
        adults = person.tax_unit("head_spouse_count", year)
        return np.where((size == 2) & (adults == 2), p.standard[2], amount)
    if code == "MI":
        return protected_income(person, period, parameters, p, size, listed)
    if code == "VA":
        # M00 uses the same county groups for MAGI and family spenddown.
        # The LTSS input defaults to I. Keep reported II/III assignments
        # for places that cannot be resolved from the county field.
        county = person.household("va_medicaid_lifc_locality_group", year)
        region = person("va_medicaid_ltss_locality_group", period)
        for i, key in enumerate(region.possible_values, 1):
            if i > 1:
                inferred = (region == region.possible_values.GROUP_I) & (
                    county == county.possible_values[key.name]
                )
                amount = np.where(
                    (region == key) | inferred,
                    listed(p["area_" + str(i)], size, extra),
                    amount,
                )
    if code in ("VT", "LA"):
        county = person.household("county", year)
        if code == "VT":
            amount = np.where(
                county == County.CHITTENDEN_COUNTY_VT,
                listed(p.chittenden, size),
                amount,
            )
        else:
            urban = (
                (county == County.EAST_BATON_ROUGE_PARISH_LA)
                | (county == County.JEFFERSON_PARISH_LA)
                | (county == County.ORLEANS_PARISH_LA)
                | (county == County.ST_BERNARD_PARISH_LA)
            )
            amount = np.where(urban, listed(p.urban, size), amount)
    return amount / p.months if code in ("PA", "VA") else amount
