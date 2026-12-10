from policyengine_us.model_api import *


class wi_capital_loss(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin capital loss (limited differently than US capital loss)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleWDf.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleWDf.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWD-Inst.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # calculate Schedule WD, Line 18
        GAIN_SOURCES = ["short_term_capital_gains", "long_term_capital_gains"]
        netcg = add(tax_unit, period, GAIN_SOURCES)
        # return Schedule WD, Line 28, as a positive amount as on form
        p = parameters(period).gov.states.wi.tax.income.additions.capital_loss.limit
        filing_status = tax_unit("filing_status", period)
        marital_status = tax_unit(
            "wi_school_property_tax_credit_marital_status", period
        )
        married_head_of_household = (
            filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
        ) & (marital_status == marital_status.possible_values.MARRIED)
        # Wis. Stat. 71.05(10)(c)2 and Schedule WD line 28(b) apply the
        # separate-return limit to married filers, including heads of household.
        limit = where(married_head_of_household, p.SEPARATE, p[filing_status])
        return where(netcg < 0, min_(limit, -netcg), 0)
