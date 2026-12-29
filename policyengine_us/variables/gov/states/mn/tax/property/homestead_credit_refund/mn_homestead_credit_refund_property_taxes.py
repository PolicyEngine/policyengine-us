from policyengine_us.model_api import *


class mn_homestead_credit_refund_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Property taxes used for the Minnesota Homestead Credit Refund"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-25.pdf#page=2"
    )

    def formula_2025(tax_unit, period, parameters):
        qualified = tax_unit(
            "mn_homestead_credit_refund_qualified_property_taxes", period
        )
        paid = add(tax_unit, period, ["real_estate_taxes"])
        return where(qualified >= 0, qualified, paid)
