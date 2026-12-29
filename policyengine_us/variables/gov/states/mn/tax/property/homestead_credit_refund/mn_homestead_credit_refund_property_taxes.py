from policyengine_us.model_api import *


class mn_homestead_credit_refund_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Property taxes used for the Minnesota Homestead Credit Refund"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-25.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-03/m1prsr-25.pdf#page=1",
    )

    def formula_2025(tax_unit, period, parameters):
        qualified = tax_unit(
            "mn_homestead_credit_refund_qualified_property_taxes", period
        )
        # Line 14 uses only current home use. Schedule M1PR-SR separately
        # compares years and adjusts for improvements.
        current = tax_unit("mn_special_refund_current_property_taxes", period)
        share = tax_unit("mn_special_refund_current_home_use_fraction", period)
        home_bill = current * where(share >= 0, min_(share, 1), 1)
        paid = add(tax_unit, period, ["real_estate_taxes"])
        return where(qualified >= 0, qualified, where(current >= 0, home_bill, paid))
