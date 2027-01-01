from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_entry,
    spouse_in_unit,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.unearned.me_tanf_cash_gifts import (
    cash_gift_receipts,
)


class me_tanf_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF unearned income other than child support per person"
    documentation = (
        "Subtract child support and excluded cash gifts before flooring each "
        "person's other unearned income at zero. A loss or an excluded gift "
        "cannot reduce earnings or another person's income."
    )
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. IV, Sections D(7) and E(4), PDF pages 7, 9
    # and Ch. III, Section B(2)(k), PDF page 8
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=7",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        gross_unearned = person("me_tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period.this_year) / 12
        counted = counts_income(person, period)

        # A gift to somebody whose income doesn't count takes no exclusion.
        gifts = counted * cash_gift_receipts(person, period)
        household_gifts = person.household.sum(gifts)
        preceding_gifts = 0
        for months in (1, 2):
            receipt_month = period.offset(-months)
            receipts = cash_gift_receipts(person, receipt_month)
            if not np.any(receipts):
                continue
            counted_then = counts_income(person, receipt_month)
            if receipt_month.this_year != period.this_year:
                counted_then = prior_year_income_status(
                    person, receipt_month, counted_then, period
                )
            preceding_gifts += person.household.sum(counted_then * receipts)
        p = parameters(period).gov.states.me.dhhs.tanf.income
        remaining = max_(p.cash_gift_exclusion - preceding_gifts, 0)
        # Share the remaining household exclusion in proportion to current gifts.
        household_exclusion = min_(household_gifts, remaining)
        gift_exclusion = (
            household_exclusion * gifts / where(household_gifts > 0, household_gifts, 1)
        )

        income = max_(gross_unearned - child_support - gift_exclusion, 0)
        return where(counted, income, 0)


def prior_year_income_status(person, month, counted, current):
    """An omitted prior state can mask all Maine membership in November/December."""
    home = person.household.reference_entity
    year = month.this_year
    missing = ~home.project(annual_entry(home, "state_code", year)) & (
        person.household("state_code", year) != StateCode.ME
    )
    if not np.any(missing):
        return counted
    # Apply the receipt month's SSI and group exclusions even when Core
    # defaults the state to California. Keep Rule 120A spousal deeming.
    excluded = person("me_tanf_excluded_from_assistance_group", month)
    ssi = person("receives_ssi", month) | (person("ssi", month) > 0)
    # The immigration test covers Maine homes only. Read it in the current month.
    eligible_status = person("me_tanf_immigration_eligible_person", current)
    member = eligible_status & ~ssi & ~excluded
    deemed = excluded & ~ssi & spouse_in_unit(person, month, member)
    return where(missing, member | deemed, counted)
