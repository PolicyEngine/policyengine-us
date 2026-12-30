"""NY Medicaid Reference Guide, Household Composition and ADC-related budgeting.

The child shares a budget with responsible parents. A parent's own budget
can include a child without making the child's income mandatory.
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
    medicaid_step_parent_index,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_rule,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    unlinked_parent,
)


def income_limit(person, period, parameters, size):
    """GIS 26 MA/05 rounds each additional person independently of the ten-person row."""
    p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
    rate = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income.fpg_rate.NY
    group = person.household("state_group_str", period)
    listed = min_(size, p.last_listed_size)
    annual = fpg(listed, group, period, parameters)
    increment = parameters(period).gov.hhs.fpg.additional_person[group]
    base = np.ceil(np.round(annual * rate / MONTHS_IN_YEAR, 2))
    extra = np.ceil(np.round(increment * rate / MONTHS_IN_YEAR, 2))
    return base + (size - listed) * extra


def family_budget(person, period, parameters):
    year = period.this_year
    ny = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
    p = ny.income
    medicaid = parameters(period).gov.hhs.medicaid.eligibility
    age = person("age_in_month", period)
    child = age < medicaid.categories.medically_needy.categories.child.age_limit.NY
    pregnant = person("is_pregnant", year)
    first, second = co_resident_parent_indices(person, year)
    is_spouse = household_spouse_rule(
        person, year, *medicaid_parent_indices(person, year)
    )
    spouse = np.full(person.count, -1, dtype=int)
    for member in household_member_indices(person):
        spouse = where((member >= 0) & is_spouse(member), member, spouse)
    certified = (
        person("is_blind", year)
        | person("meets_ssi_disability_criteria", year)
        | (person("social_security_disability", period) > 0)
    )
    exclude_parents = certified & (age >= ny.parental_income_exclusion_age)
    count_parents = child & ~pregnant & ~exclude_parents
    step = medicaid_step_parent_index(person, year, spouse=spouse)
    supported = person("ny_medicaid_excess_income_stepparent_provides_support", period)
    linked = has_parent_ids(person, year)
    parent = unlinked_parent(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    dependent = person("is_tax_unit_dependent", year)
    filer = person("is_tax_unit_head_or_spouse", year) & ~dependent
    receiving_assistance = (
        person("receives_ssi", period)
        | (person("ssi", period) > 0)
        | person("ny_medicaid_excess_income_cash_assistance", period)
    )
    row = np.arange(person.count)
    # Keep current support separate so the exclusion applies once per budget.
    earned = person("ny_medicaid_excess_income_countable_earnings", period)
    support = max_(add(person, period, ["child_support_received", "alimony_income"]), 0)
    other = max_(
        add(
            person,
            period,
            ["ssi_unearned_income", "interest_income", "dividend_income"],
        )
        - support
        - max_(person("ssi_rental_income", period), 0),
        0,
    )
    reduced_cap = person(
        "ny_medicaid_excess_income_care_payer_part_time_or_partial_month", period
    )
    care = min_(
        max_(person("ny_medicaid_excess_income_care_expense", period), 0),
        p.care_limit.calc(age) - reduced_cap * p.care_limit_reduction,
    )
    premium = max_(person("medicaid_eligibility_health_insurance_premiums", period), 0)
    partnership = person("ny_medicaid_excess_income_partnership_policyholder", period)
    allowance = medicaid.long_term_care.financial.federal.mmmna.maximum
    premium = premium + partnership * allowance * where(
        spouse >= 0, 1, p.partnership_single_share
    )
    values = np.stack((1 + pregnant.astype(int), earned, other, support, care, premium))
    required = values.copy()
    optional = np.zeros_like(required)
    for member in household_member_indices(person):
        valid = (member >= 0) & (member != row) & ~receiving_assistance[member]
        same_unit = tax_unit == tax_unit[member]
        # Use the parent and tax-unit proxies only in the absence of links.
        resident_parent = (
            (first == member) | (second == member) | ((step == member) & supported)
        )
        inferred_parent = (
            ~linked & same_unit & (parent[member] | (dependent & filer[member]))
        )
        required_parent = count_parents & (resident_parent | inferred_parent)
        mandatory = valid & (required_parent | (member == spouse))
        own_child = (first[member] == row) | (second[member] == row)
        own_child = own_child | (
            ~linked[member] & same_unit & (parent | (filer & dependent[member]))
        )
        sibling = (
            (first >= 0) & ((first == first[member]) | (first == second[member]))
        ) | ((second >= 0) & ((second == first[member]) | (second == second[member])))
        sibling = sibling | (
            ~linked & ~linked[member] & same_unit & dependent & dependent[member]
        )
        related_child = child[member] & (own_child | (child & ~pregnant & sibling))
        required = required + values[:, member] * mandatory
        optional = optional + values[:, member] * (valid & ~mandatory & related_child)

    def budget(amounts):
        size, earnings, other_income, current_support, care_cost, premiums = amounts
        net = (
            max_(earnings - care_cost, 0)
            + other_income
            + max_(current_support - p.support_disregard, 0)
        )
        return size, max_(net - premiums, 0)

    # The district first includes optional relatives and then tries without
    # them. Use the lower liability when the applicant can choose.
    broad_size, broad_income = budget(required + optional)
    core_size, core_income = budget(required)
    broad_excess = broad_income - income_limit(person, period, parameters, broad_size)
    core_excess = core_income - income_limit(person, period, parameters, core_size)
    narrow = (broad_excess > 0) & (core_excess < broad_excess)
    return where(narrow, core_size, broad_size), where(
        narrow, core_income, broad_income
    )
