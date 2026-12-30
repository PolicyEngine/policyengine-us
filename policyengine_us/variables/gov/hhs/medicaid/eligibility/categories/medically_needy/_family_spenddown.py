"""Family budgets under 42 CFR 435.831 and state elections."""

import numpy as np
from policyengine_us.model_api import MONTHS_IN_YEAR, add
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._iowa_family import (
    iowa_family_total,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._michigan_family import (
    protected_income,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.va_medicaid_medically_needy_youth_status import (
    va_youth_budget,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_indices,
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


def budget_value(person, period, parameters, variable):
    """Restore calculated amounts on rows Core padded for a partial report."""
    name = variable.__name__
    values = person(name, period)
    entered = person(f"{name}_entered", period)
    if not entered.any() or entered.all():
        return values
    return np.where(entered, values, variable.formula(person, period, parameters))


def family_earnings(person, period):
    # Active Schedule F and K-1 earnings are separate from self-employment.
    return np.maximum(
        add(
            person,
            period,
            [
                "ssi_earned_income",
                "farm_operations_income",
                "partnership_self_employment_net_earnings",
            ],
        ),
        0,
    )


def tn_excluded_spouse(person, period, parameters, spouse):
    # TennCare 010.040 sections 4 and 5(d). Only a spouse outside the
    # eligibility group is subject to the one-person deeming threshold.
    mn = parameters(period).gov.hhs.medicaid.eligibility.categories.medically_needy
    p = mn.family.TN
    age = person("age_in_month", period)
    outside = (spouse >= 0) & (age[spouse] >= mn.categories.child.age_limit.TN)
    earned = np.maximum(family_earnings(person, period) - p.earned_exclusion, 0)
    other = np.maximum(person("ssi_gross_unearned_income", period), 0)
    support = np.clip(person("child_support_received", period), 0, p.support_exclusion)
    return outside & ((earned + other - support)[spouse] <= p.standard[0])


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
    child = (age < groups.child.age_limit[state]) | person(
        "is_medicaid_medically_needy_student", period
    )
    va = state == "VA"
    if va.any():
        youth, separate = va_youth_budget(person, period, parameters)
        child = child | (va & youth)
    if not resources and (state == "PA").any():
        # 55 Pa. Code 181.285. Count actual contributions to an older
        # applicant, not all the income of a co-resident parent.
        pa = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.PA
        child = child & ((state != "PA") | (age < pa.parent_income_age_limit))
    spouse = household_spouse_indices(person, year)
    # A married Tennessee applicant does not have a parental budget.
    child = child & ~((state == "TN") & (spouse >= 0))
    # Utah 404-5 B.3. A parent receiving SSI contributes neither
    # income nor resources to the child's or spouse's budget.
    applicant = values
    if (state == "UT").any():
        excluded = (state == "UT") & person("receives_ssi", period)
        values = np.where(excluded, 0, values)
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
    include = spouse >= 0
    if (state == "PA").any():
        # Keep the spouse index for the parent lookup above, even when
        # the couple now has separate monthly budgets.
        include = include & ~person("pa_ssp_spouse_is_individual", period)
    if not resources and (state == "TN").any():
        include = include & ~(
            (state == "TN") & tn_excluded_spouse(person, period, parameters, spouse)
        )
    total = (
        applicant + np.where(include, values[spouse], 0) + np.where(child, parents, 0)
    )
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
    if code == "TN":
        # Change only the default income standard. A reported state unit
        # and the separate resource calculation retain their own sizes.
        spouse = household_spouse_indices(person, year)
        excluded = tn_excluded_spouse(person, period, parameters, spouse)
        entered = person("medicaid_family_medically_needy_budget_size_entered", period)
        size = np.maximum(size - (excluded & ~entered), 1)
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
    if code == "NH":
        # SPA 25-0019 section C extends the table using TANF. Assume the
        # increase per additional member is the marginal FANF standard
        # using the calendar-year guideline, as in nh_fanf_payment_standard.
        gov = parameters(period).gov
        rate = gov.states.nh.dhhs.fanf.payment_standard.fpg_rate
        extra = gov.hhs.fpg.additional_person["CONTIGUOUS_US"] * rate / MONTHS_IN_YEAR
    amount = listed(p.standard, size, extra)
    if code == "WA":
        return np.maximum(amount, ssi.individual)
    if code == "CA":
        # A two-adult budget can include spouses filing separate returns.
        couple = household_spouse_indices(person, year) >= 0
        return np.where((size == 2) & couple, p.standard[2], amount)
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
