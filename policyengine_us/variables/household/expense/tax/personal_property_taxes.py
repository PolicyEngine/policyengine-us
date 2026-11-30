from policyengine_us.model_api import *


class personal_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Deductible state and local personal property taxes"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Federal Schedule A line 5c. Include taxes based on the property's "
        "value alone and imposed annually."
    )
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=6"

    def formula(tax_unit, period, parameters):
        return tax_unit("sc_federal_itemized_personal_property_taxes", period)
