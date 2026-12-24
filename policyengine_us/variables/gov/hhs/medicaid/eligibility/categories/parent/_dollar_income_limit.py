from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def medicaid_parent_magi_disregard(person, period, parameters, state_code):
    """Return the five-point disregard that applies at the parent limit.

    42 U.S.C. 1396a(e)(14)(I) and 42 CFR 435.603(d)(4) give the disregard at
    the highest MAGI standard under which the person can be eligible, and not
    to place the person in a particular group. A parent who can be in the
    adult group gets it there, through that group's 1.38 limit. A parent who
    can't be in it gets the disregard at the parent limit: one aged 65 or
    over, one with Medicare, one whose child has no coverage (42 CFR
    435.119(b) and (c)), and every parent when the state has no adult group. People who are pregnant or under 19 have higher standards of
    their own, which the model tests before the parent group.
    """
    p = parameters(period).gov.hhs.medicaid.eligibility.categories
    state_has_adult_group = (
        p.adult.income_limit[state_code.name] > 0
        and "is_adult_for_medicaid" in p.covered
    )
    if not state_has_adult_group:
        return p.parent.fpl_disregard
    can_be_in_adult_group = person("is_adult_for_medicaid_nfc", period)
    return where(can_be_in_adult_group, 0, p.parent.fpl_disregard)


def medicaid_parent_dollar_income_limit(
    person, period, parameters, state_code, income_limit, amount
):
    """Convert a state's monthly dollar table to a share of the guideline.

    ``amount`` lists monthly dollars by household size. ``income_limit`` holds
    ``max_household_size`` and, where the state publishes one, the amount for
    each ``additional_person``. Without that amount, families above the
    largest listed size keep the national entry, not an inferred amount.
    """
    size = person("medicaid_household_size", period)
    max_size = income_limit.max_household_size
    listed_size = np.clip(size, 1, max_size).astype(int)
    monthly_limit = amount[listed_size]
    has_additional_amount = "additional_person" in income_limit
    if has_additional_amount:
        monthly_limit = (
            monthly_limit + max_(size - max_size, 0) * income_limit.additional_person
        )
    state_group = person.household("state_group_str", period)
    # A group of nobody has no guideline of its own, so read size one.
    annual_fpg = fpg(max_(size, 1), state_group, period, parameters)
    limit = (
        monthly_limit * MONTHS_IN_YEAR / annual_fpg
    ) + medicaid_parent_magi_disregard(person, period, parameters, state_code)
    if has_additional_amount:
        return limit
    national = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
    return where(size > max_size, national.income_limit[state_code.name], limit)
