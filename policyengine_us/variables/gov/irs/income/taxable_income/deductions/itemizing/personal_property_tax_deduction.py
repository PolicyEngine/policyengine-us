from policyengine_us.model_api import *


class personal_property_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Personal property taxes deductible on Schedule A before the SALT cap"
    unit = USD
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=6"

    def formula(tax_unit, period, parameters):
        return max_(0, tax_unit("personal_property_taxes", period))
