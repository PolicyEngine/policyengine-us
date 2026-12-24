from policyengine_us.model_api import *


class il_tanf_investment_sale_profit(Variable):
    value_type = float
    entity = Person
    label = "Illinois TANF profit from investment sales"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=15294"

    def formula(person, period, parameters):
        # PM 08-01-07-g budgets the profit on each sale. The inputs net sales
        # within a holding period, so only a loss across a whole period drops out.
        short_term = person("short_term_capital_gains", period)
        long_term = person("long_term_capital_gains", period)
        profit = max_(short_term, 0) + max_(long_term, 0)
        # Parts that aren't zero win. Otherwise the total counts, even beside
        # parts entered as zero.
        has_parts = (short_term != 0) | (long_term != 0)
        return where(has_parts, profit, max_(person("capital_gains", period), 0))
