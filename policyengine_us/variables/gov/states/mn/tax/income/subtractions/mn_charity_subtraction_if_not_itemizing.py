from policyengine_us.model_api import *


class mn_charity_subtraction_if_not_itemizing(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota charity subtraction if taking the standard deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.7",
        # 2026 Schedule M1M, Worksheet for Line 13
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=4",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        charity = tax_unit("mn_charitable_deduction", period)
        p = parameters(period).gov.states.mn.tax.income.subtractions.charity
        return p.fraction * max_(0, charity - p.threshold)
