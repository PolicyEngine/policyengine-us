from policyengine_us.model_api import *


class co_ptc_rebate_heat_grant(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate heat grant"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF page 3, C.R.S. 39-31-101(2.1)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=3",
        # PDF page 5, C.R.S. 39-31-102(6): no more than heat expenses paid
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=5",
    )
    defined_for = "co_ptc_rebate_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate.heat
        reduction = tax_unit("co_ptc_rebate_phase_out_reduction", period)
        cap = max_(p.maximum - reduction, p.flat_amount)
        expenses = tax_unit("co_ptc_rebate_heat_expenses", period)
        return min_(expenses, cap)
