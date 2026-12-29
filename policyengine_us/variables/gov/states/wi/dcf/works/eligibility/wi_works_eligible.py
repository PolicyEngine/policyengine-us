from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    arp_applicants,
    custodial_applicants,
    custodial_parent_indices,
    dependent_children,
    has_linked_child,
    qualified_applicants,
    other_parent_or_spouse,
    reported_values,
    selected_coparents,
    split_family_pairs,
)
from policyengine_us.variables.gov.states.wi.dcf.works.eligibility.wi_works_income_eligible import (
    _annual_guideline,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
    household_member_indices,
)


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def annual_cents(monthly):
    return np.rint(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100)


def source_cents(person, name, period):
    monthly = person(name, period)
    # Annual inputs can have fractional monthly cents. An amount entered
    # for this month instead has a whole-cent monthly basis.
    entered = reported_values(person, name, period)
    return where(
        np.not_equal(entered, None),
        cents(monthly) * MONTHS_IN_YEAR,
        annual_cents(monthly),
    )


def family_eligible(person, period, parameters, children, candidates, pairs, income_ok):
    # Wis. Stat. 49.141(1)(s) and 49.145(3). Repeated links to the same
    # parent must not add that parent's income more than once.
    parent, other = pairs
    keep = candidates[parent]
    if not np.any(keep):
        return candidates & income_ok
    parent, other = parent[keep], other[keep]
    year = period.this_year
    p = parameters(period).gov.states.wi.dcf.works
    unit_size = person.spm_unit("spm_unit_size", year)
    other_children = person.spm_unit.sum(children)[other]
    size = unit_size[parent] + 1 + other_children
    earned = source_cents(person, "tanf_gross_earned_income", period)
    child_income = source_cents(
        person, "tanf_gross_unearned_income", period
    ) - source_cents(person, "child_support_received", period)
    adult_income = earned + child_income
    outside_income = adult_income[other].copy()
    own_income = adult_income[parent].copy()
    own_size = np.ones_like(parent)
    other_size = np.ones_like(parent)
    shared = np.zeros_like(parent, dtype=bool)
    relatives = np.zeros_like(parent)
    # Count each child once even if both parents have custody. The other
    # unit's children are already in size, but their income is still missing.
    # W-2 Manual 3.2.7 and 3.2.8.1 exclude child earnings and support.
    first, second = custodial_parent_indices(person, year)
    has_dependent = has_linked_child(person, year, children)
    unit = person.spm_unit.reference_entity.members_entity_id
    for member in household_member_indices(person):
        child = member[parent]
        linked = (
            (first[child] == parent)
            | (second[child] == parent)
            | (first[child] == other)
            | (second[child] == other)
        )
        dependent = (child >= 0) & children[child] & linked
        here = unit[child] == unit[parent]
        there = unit[child] == unit[other]
        shared |= dependent & (
            ((first[child] == parent) & (second[child] == other))
            | ((first[child] == other) & (second[child] == parent))
        )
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
        size += dependent & ~here & ~there
        outside_income += where(dependent & ~here, child_income[child], 0)

    # Keep the unit fallback for unidentified relatives and unlinked children.
    other_known = other_size == unit_size[other]
    resolved = (own_size + relatives == unit_size[parent]) & (
        other_size == 1 + other_children
    )
    size -= where(resolved, relatives, 0)
    unit_income = annual_cents(
        person.spm_unit("wi_works_countable_income", period)[parent]
    )
    income = where(resolved, own_income, unit_income) + outside_income
    state = person.household("state_group_str", year)[parent]
    limit = np.rint(fpg(size, state, year, parameters) * p.income_limit.rate * 100)
    # Without a child in this unit the local group may have selected
    # the applicant's mother. Screen the applicant before choosing a parent.
    correct = resolved & shared & (relatives > 0) & (own_size == 1)
    if np.any(correct) and p.income_limit.fpg_adoption_month:
        rate = p.income_limit
        day = person.spm_unit("wi_works_application_day", period)[parent]
        month = period.start.month
        prior = (month < rate.fpg_adoption_month) | (
            (month == rate.fpg_adoption_month)
            & (day > 0)
            & (day < rate.fpg_adoption_day)
        )
        guideline = where(
            prior,
            _annual_guideline(own_size, state, year.last_year, parameters),
            _annual_guideline(own_size, state, year, parameters),
        )
        own_limit = np.rint(guideline.astype(np.float64) * rate.rate * 100)
        income_ok[parent[correct]] = (own_income <= own_limit)[correct]

    selected = selected_coparents(
        person, period, children, candidates & income_ok, pairs
    )
    # Only the applicant's resources include the home's vehicle allowance.
    accounts = (
        cents(person("bank_account_assets", year)[other])
        + cents(person("stock_assets", year)[other])
        + cents(person("bond_assets", year)[other])
    )
    cash = cents(person.spm_unit("spm_unit_cash_assets", year)[other])
    resources = cents(person.spm_unit("wi_works_countable_resources", year)[parent])
    resources += where(other_known, max_(cash, accounts), accounts)
    eligible = selected.copy()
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
        applicants = family_eligible(
            person,
            period,
            parameters,
            children,
            custodial & qualified,
            pairs,
            spm_unit.project(income).copy(),
        )
        has_applicant = spm_unit.any(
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

        return resources & (spm_unit.any(applicants) | (income & has_applicant))
