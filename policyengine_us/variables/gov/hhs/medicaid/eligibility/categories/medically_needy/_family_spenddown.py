"""Family budgets under 42 CFR 435.831 and state elections."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    unlinked_parent,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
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


def budget_value(person, period, parameters, variable):
    """Restore calculated amounts on rows Core padded for a partial report."""
    name = variable.__name__
    values = person(name, period)
    entered = person(f"{name}_entered", period)
    if not entered.any() or entered.all():
        return values
    return np.where(entered, values, variable.formula(person, period, parameters))


def family_total(person, period, parameters, values, *, resources=False):
    # 42 CFR 435.602. Parent ids identify co-resident responsible parents.
    # In their absence use the existing family parent proxy. Sibling income
    # is never attributed to the applicant solely because they live together.
    year = period.this_year
    groups = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
    state = person.household("state_code_str", year)
    age = person("age_in_month", period)
    child = age < groups.child.age_limit[state]
    if not resources and (state == "PA").any():
        # 55 Pa. Code 181.285. Count actual contributions to an older
        # applicant, not all the income of a co-resident parent.
        pa = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.PA
        child = child & ((state != "PA") | (age < pa.parent_income_age_limit))
    spouse = medicaid_established_spouse_indices(person, year)
    # A married Tennessee applicant does not have a parental budget.
    child = child & ~((state == "TN") & (spouse >= 0))
    first, second = co_resident_parent_indices(person, year)
    parents = np.where(first >= 0, values[first], 0) + np.where(
        second >= 0, values[second], 0
    )
    head = unlinked_parent(person, year)
    # A return may include a child living with the other parent. Both
    # fallback methods require residence and exclude an already counted spouse.
    family = person.family.reference_entity.members_entity_id
    unit = person.tax_unit.reference_entity.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    own = np.arange(person.count)
    proxy = np.zeros(person.count)
    fallback = np.zeros(person.count)
    has_proxy = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = (member >= 0) & (member != own) & (member != spouse)
        parent = other & (family[member] == family) & head[member]
        claimant = other & (unit[member] == unit) & filer[member]
        has_proxy = has_proxy | parent
        proxy = proxy + np.where(parent, values[member], 0)
        fallback = fallback + np.where(claimant, values[member], 0)
    proxy = np.where(~has_proxy & dependent, fallback, proxy)
    parents = np.where(has_parent_ids(person, year), parents, proxy)
    return (
        values + np.where(spouse >= 0, values[spouse], 0) + np.where(child, parents, 0)
    )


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
                parent = person("is_medically_needy_caretaker_for_medicaid", year)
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
        # A two-adult budget can include spouses filing separate returns.
        couple = medicaid_established_spouse_indices(person, year) >= 0
        return np.where((size == 2) & couple, p.standard[2], amount)
    if code in ("MI", "VA"):
        field = (
            "mi_medicaid_ltss_shelter_area"
            if code == "MI"
            else "va_medicaid_ltss_locality_group"
        )
        region = person(field, period)
        for i, key in enumerate(region.possible_values, 1):
            if i > 1:
                amount = np.where(
                    region == key, listed(p["area_" + str(i)], size, extra), amount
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
