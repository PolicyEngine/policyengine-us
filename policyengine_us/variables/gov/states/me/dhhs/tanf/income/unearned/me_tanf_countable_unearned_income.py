from policyengine_us.model_api import *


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

        gross_unearned = add(spm_unit, period, ["me_tanf_gross_unearned_income"])
        child_support = add(spm_unit, period, ["child_support_received"])
        child_support_deduction = min_(child_support, p.child_support_deduction)

        cash_gifts = add(spm_unit, period, ["financial_assistance"])
        # Apply one monthly share of the three-month limit to the unit.
        gift_exclusion = min_(max_(cash_gifts, 0), p.income.cash_gift_exclusion)

        return max_(gross_unearned - child_support_deduction - gift_exclusion, 0)
