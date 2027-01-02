from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wi.dcf.works.income.wi_works_countable_income import (
    unit_income,
)
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    arp_applicants,
    custodial_applicants,
    custodial_parent_indices,
    dependent_children,
    earnings_and_profit,
    has_linked_child,
    qualified_applicants,
    other_parent_or_spouse,
    reported_values,
    selected_coparents,
    split_family_pairs,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
    household_member_indices,
)


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def annual_cents(monthly):
    return np.rint(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100)


def source_cents(person, name, period, monthly=None):
    if monthly is None:
        monthly = person(name, period)
    # Annual inputs can have fractional monthly cents. An amount entered
    # for this month instead has a whole-cent monthly basis.
    entered = reported_values(person, name, period)
    return where(
        np.not_equal(entered, None),
        cents(monthly) * MONTHS_IN_YEAR,
        annual_cents(monthly),
    )


def family_eligible(person, period, parameters, children, candidates, pairs):
    # Wis. Stat. 49.141(1)(s) and 49.145(3). Repeated links to the same
    # parent must not add that parent's income more than once.
    parent, other = pairs
    keep = candidates[parent]
    if not np.any(keep):
        return candidates
    parent, other = np.unique(np.stack((parent[keep], other[keep])), axis=1)
    unit = person.spm_unit.reference_entity.members_entity_id
    # Reduce partner amounts by applicant. A spouse can also be a coparent,
    # and two partners can share a unit with the same dependent children.
    _, unit_rows, group, adults = np.unique(
        np.stack((parent, unit[other]), axis=1),
        axis=0,
        return_index=True,
        return_inverse=True,
        return_counts=True,
    )

    def family_sum(amount):
        return np.bincount(parent, weights=amount)[parent]

    def unit_sum(amount):
        return np.bincount(parent[unit_rows], weights=amount[unit_rows])[parent]

    year = period.this_year
    p = parameters(period).gov.states.wi.dcf.works
    unit_size = person.spm_unit("spm_unit_size", year)
    other_children = person.spm_unit.sum(children)[other]
    size = (
        unit_size[parent] + family_sum(np.ones_like(other)) + unit_sum(other_children)
    )
    # Match the unit's January 2011 start for business income.
    if year.start.year >= 2011:
        wages, profit = earnings_and_profit(person, period, parameters)
        earned = source_cents(person, "tanf_gross_earned_income", period, wages)
        earned += annual_cents(profit)
    else:
        earned = source_cents(person, "tanf_gross_earned_income", period)
    child_income = source_cents(
        person, "tanf_gross_unearned_income", period
    ) - source_cents(person, "child_support_received", period)
    # W-2 Manual 3.2.7.2 counts an adult's SSI, but not a child's.
    ssi = where(person("is_adult", year), source_cents(person, "ssi", period), 0)
    adult_income = earned + child_income + ssi
    outside_income = family_sum(adult_income[other])
    own_income = adult_income[parent].copy()
    own_size = np.ones_like(parent)
    other_size = np.zeros_like(parent)
    relatives = np.zeros_like(parent)
    balances = (
        cents(person("bank_account_assets", year))
        + cents(person("stock_assets", year))
        + cents(person("bond_assets", year))
    )
    equity = max_(person("wi_works_available_other_real_estate_equity", year), 0)
    savings = balances + cents(equity)
    own_savings = savings[parent]
    outside_savings = family_sum(savings[other])
    # Count each child once even if both parents have custody. The other
    # unit's children are already in size, but their income is still missing.
    # W-2 Manual 3.2.7 and 3.2.8.1 exclude child earnings and support.
    first, second = custodial_parent_indices(person, year)
    has_dependent = has_linked_child(person, year, children)
    for member in household_member_indices(person):
        child = member[parent]
        linked = (
            (first[child] == parent)
            | (second[child] == parent)
            | (first[child] == other)
            | (second[child] == other)
        )
        dependent = (child >= 0) & children[child] & (family_sum(linked) > 0)
        here = unit[child] == unit[parent]
        there = unit[child] == unit[other]
        relatives += (
            (child >= 0)
            & here
            & ~children[child]
            & ~has_dependent[child]
            & ((first[parent] == child) | (second[parent] == child))
        )
        own_size += dependent & here
        own_income += where(dependent & here, child_income[child], 0)
        other_size += dependent & there
        size += dependent & ~here & (family_sum(there) == 0)
        outside_income += where(dependent & ~here, child_income[child], 0)
        own_savings += where(dependent & here, savings[child], 0)
        outside_savings += where(dependent & ~here, savings[child], 0)

    # Take out the applicant's own parents if links identify everybody in the
    # unit and each child in the other one. Otherwise keep the unit's totals.
    other_known = other_size + adults[group] == unit_size[other]
    resolved = (own_size + relatives == unit_size[parent]) & (
        family_sum(other_size != other_children) == 0
    )
    removed = where(resolved, relatives, 0)
    size -= removed
    spm_unit = person.spm_unit.reference_entity
    totals = annual_cents(spm_unit.project(unit_income(spm_unit, period, parameters)))
    # Only countable sources can explain an entered total. A dependent's
    # earnings cannot offset the unallocated income of either unit.
    # An inferred whole-unit total can already include stepchildren's
    # wages. Only a reported total is independent of those earnings.
    name = "wi_works_countable_income"
    monthly = reported_values(spm_unit, name, period, "spm_units")
    annual = reported_values(spm_unit, name, year, "spm_units")
    entered = spm_unit.project(np.not_equal(monthly, None) | np.not_equal(annual, None))
    countable = where(entered & children, child_income, adult_income)
    unallocated = totals - person.spm_unit.sum(countable)
    # In a resolved unit only the applicant and linked children can
    # explain an entered total. The applicant's parents are outside W-2.
    own_extra = where(
        entered[parent] & (removed > 0),
        totals[parent] - own_income,
        unallocated[parent],
    )
    income = where(resolved, own_income + max_(own_extra, 0), totals[parent])
    income += outside_income + unit_sum(
        where(other_known & entered[other], max_(unallocated[other], 0), 0)
    )
    state = person.household("state_group_str", year)[parent]
    limit = np.rint(fpg(size, state, year, parameters) * p.income_limit.rate * 100)
    # Cash entered for a unit can exceed the accounts of its members.
    cash = cents(person.spm_unit("spm_unit_cash_assets", year))
    extra_cash = max_(cash - person.spm_unit.sum(balances), 0)
    # Only the applicant's resources include the home's vehicle allowance.
    vehicles = person.household("household_vehicles_value", year)
    vehicles = cents(max_(vehicles - p.asset.vehicle_exclusion, 0))
    resources = where(
        removed > 0,
        own_savings + extra_cash[parent] + vehicles[parent],
        cents(person.spm_unit("wi_works_countable_resources", year)[parent]),
    )
    resources += outside_savings + unit_sum(where(other_known, extra_cash[other], 0))
    eligible = candidates.copy()
    over_limit = (income > limit) | (resources > np.rint(p.asset.limit * 100))
    eligible[parent[over_limit]] = False
    return eligible


class wi_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Works eligible"
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141/1/b",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/145",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/02/2.02.1_List_of_Criteria.htm",
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/101_199/101/09",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        income = spm_unit("wi_works_income_eligible", period)
        resources = spm_unit("wi_works_resources_eligible", period)
        qualified = qualified_applicants(person, period)
        custodial = custodial_applicants(person, period, parameters)
        p = parameters(period).gov.states.wi.dcf.works.placement
        # Section 49.145(2)(q) precludes a second employment placement.
        # An existing position in this unit already uses its single grant.
        children = dependent_children(person, period, parameters)
        elsewhere = other_parent_or_spouse(
            person,
            period.this_year,
            children,
            person("wi_works_in_employment_position", period),
            outside_unit=True,
        )
        qualified = qualified & ~elsewhere
        pairs = split_family_pairs(person, period.this_year, children)
        selected = selected_coparents(
            person,
            period,
            children,
            custodial & qualified & spm_unit.project(income),
            pairs,
            parameters,
        )
        applicants = family_eligible(
            person, period, parameters, children, selected, pairs
        )
        has_applicant = spm_unit.any(applicants) | spm_unit.any(
            arp_applicants(person, period, p, custodial, qualified)
        )

        # Only use the general TANF proxy when family details are missing.
        missing_family_details = (spm_unit.nb_persons() == 1) & ~spm_unit.any(
            children
            | person("is_pregnant", period)
            | household_has_parent_ids(person, period.this_year)
        )
        # The federal age limits do not cover the earliest W-2 periods.
        if has_input_for_period(
            spm_unit.simulation, "is_demographic_tanf_eligible", period
        ):
            demographic = spm_unit("is_demographic_tanf_eligible", period)
            has_applicant |= (
                missing_family_details & demographic & spm_unit.any(qualified)
            )

        return income & resources & has_applicant
