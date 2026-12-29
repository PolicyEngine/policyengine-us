from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.unearned.me_tanf_cash_gifts import (
    cash_gift_receipts,
)


class me_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=8",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # Per 22 M.R.S. Section 3762: First $50/month of child support
        # is excluded from income calculations
        p = parameters(period).gov.states.me.dhhs.tanf

        person = spm_unit.members
        support = person("child_support_received", period.this_year) / 12
        gross = person("me_tanf_gross_unearned_income", period)
        # Rule 120A IV E(4): preserve support whoever reports it.
        counted = counts_income(person, period)
        gross_unearned = spm_unit.sum(where(counted, gross, support))
        child_support = spm_unit.sum(support)
        child_support_deduction = min_(child_support, p.child_support_deduction)

        allocated = dependent_allocation(spm_unit, period, parameters)
        # A gift to somebody whose income doesn't count takes no exclusion.
        gifts = counted * cash_gift_receipts(person, period)
        household_gifts = spm_unit.household.sum(gifts)
        preceding_gifts = sum(
            spm_unit.household.sum(
                counted * cash_gift_receipts(person, period.offset(-months))
            )
            for months in (1, 2)
        )
        remaining = max_(p.income.cash_gift_exclusion - preceding_gifts, 0)
        # Share the remaining household exclusion in proportion to current gifts.
        household_exclusion = min_(household_gifts, remaining)
        unit_gifts = spm_unit.sum(gifts)
        gift_exclusion = (
            household_exclusion
            * unit_gifts
            / where(household_gifts > 0, household_gifts, 1)
        )

        return max_(
            gross_unearned - allocated - child_support_deduction - gift_exclusion, 0
        )
