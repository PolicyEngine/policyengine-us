from policyengine_us.model_api import *


class wi_capital_loss_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin limit on the net capital loss that offsets ordinary income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/10/c",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWD-Inst.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.additions.capital_loss.limit
        filing_status = tax_unit("filing_status", period)
        married_head_of_household = tax_unit("wi_married_head_of_household", period)
        # Wis. Stat. 71.05(10)(c)2 and Schedule WD line 28(b) apply the
        # separate-return limit to married filers, including heads of household.
        return where(married_head_of_household, p.SEPARATE, p[filing_status])
