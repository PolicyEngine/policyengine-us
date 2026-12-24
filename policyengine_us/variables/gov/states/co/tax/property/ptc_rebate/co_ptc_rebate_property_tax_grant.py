from policyengine_us.model_api import *


class co_ptc_rebate_property_tax_grant(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate property tax grant"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF page 3, C.R.S. 39-31-101(2)(d) and (4)(a)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=3",
    )
    defined_for = "co_ptc_rebate_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate.property_tax
        reduction = tax_unit("co_ptc_rebate_phase_out_reduction", period)
        cap = max_(p.maximum - reduction, p.flat_amount)
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        rent = add(tax_unit, period, ["rent"])
        # Rent counts at a tax-equivalent share.
        expenses = property_tax + p.rent_rate * rent
        return min_(expenses, cap)
