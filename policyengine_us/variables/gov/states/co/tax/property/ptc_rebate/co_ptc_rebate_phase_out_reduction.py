from policyengine_us.model_api import *


class co_ptc_rebate_phase_out_reduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate phase-out reduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 3-4, C.R.S. 39-31-101(2)(d), (2.1) and (5)(d)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=3",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate.phase_out
        married = tax_unit("tax_unit_married", period)
        threshold = where(married, p.threshold.spouses, p.threshold.individual)
        income = tax_unit("co_ptc_rebate_income", period)
        return p.rate * max_(income - threshold, 0)
