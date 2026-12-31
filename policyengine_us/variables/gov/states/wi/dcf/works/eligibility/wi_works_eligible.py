from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    arp_applicants,
    custodial_applicants,
    custodial_parent_indices,
    dependent_children,
    qualified_applicants,
    other_parent_or_spouse,
    selected_coparents,
    split_family_pairs,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
    household_member_indices,
)


def annual_cents(monthly):
    return np.rint(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100)


def family_eligible(person, period, parameters, children, selected, pairs):
    # Wis. Stat. 49.141(1)(s) and 49.145(3). Repeated links to the same
    # parent must not add that parent's income more than once.
    parent, other = pairs
    keep = selected[parent]
    if not np.any(keep):
        return selected
    parent, other = parent[keep], other[keep]
    year = period.this_year
    p = parameters(period).gov.states.wi.dcf.works
    size = (
        person.spm_unit("spm_unit_size", year)[parent]
        + 1
        + person.spm_unit.sum(children)[other]
    )
    unearned = person("tanf_gross_unearned_income", period)
    support = person("child_support_received", period)
    income = (
        annual_cents(person.spm_unit("wi_works_countable_income", period)[parent])
        + annual_cents(person("tanf_gross_earned_income", period)[other])
        + annual_cents(unearned[other])
        - annual_cents(support[other])
    )
    # Count each child once even if both parents have custody. The other
    # unit's children are already in size, but their income is still missing.
    # W-2 Manual 3.2.7 and 3.2.8.1 exclude child earnings and support.
    first, second = custodial_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    for member in household_member_indices(person):
        child = member[parent]
        linked = (
            (first[child] == parent)
            | (second[child] == parent)
            | (first[child] == other)
            | (second[child] == other)
        )
        outside = (
            (child >= 0) & children[child] & linked & (unit[child] != unit[parent])
        )
        size += outside & (unit[child] != unit[other])
        income += where(
            outside, annual_cents(unearned[child]) - annual_cents(support[child]), 0
        )
    state = person.household("state_group_str", year)[parent]
    limit = np.rint(fpg(size, state, year, parameters) * p.income_limit.rate * 100)
    # The applicant's resources already include the home's vehicles.
    resources = (
        person.spm_unit("wi_works_countable_resources", year)[parent]
        + person("bank_account_assets", year)[other]
        + person("stock_assets", year)[other]
        + person("bond_assets", year)[other]
    )
    eligible = selected.copy()
    eligible[parent[(income > limit) | (resources > p.asset.limit)]] = False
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
        )
        has_applicant = spm_unit.any(
            family_eligible(person, period, parameters, children, selected, pairs)
            | arp_applicants(person, period, p, custodial, qualified)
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
