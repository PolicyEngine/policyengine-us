from policyengine_us.model_api import *


class co_ptc_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate"
    documentation = (
        "The Department of Revenue pays the rebate on Form DR 0104PTC, "
        "outside the income tax return. Claimants may receive both the "
        "property tax grant and the heat grant, C.R.S. 39-31-101(1.5)(a)(III)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=2",
        "https://tax.colorado.gov/PTC-rebate",
    )
    defined_for = StateCode.CO
    adds = ["co_ptc_rebate_property_tax_grant", "co_ptc_rebate_heat_grant"]
