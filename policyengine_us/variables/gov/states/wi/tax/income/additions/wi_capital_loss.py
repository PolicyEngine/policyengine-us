from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class wi_capital_loss(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin capital loss (limited differently than US capital loss)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleWDf.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleWDf.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Schedule WD line 18 combines the filers' gains and losses, including
        # capital gain distributions on line 14.
        netcg = filer_schedule_d_lines(tax_unit, period).line_16
        # return Schedule WD, Line 28, as a positive amount as on form
        p = parameters(period).gov.states.wi.tax.income.additions
        filing_status = tax_unit("filing_status", period)
        limit = p.capital_loss.limit[filing_status]
        return where(netcg < 0, min_(limit, -netcg), 0)
