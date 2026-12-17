from policyengine_us.model_api import *


class va_conformity_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia conformity subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    documentation = "Conformity subtraction from Virginia Schedule ADJ line 6a, entered as a positive amount."
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-adj-2025.pdf#page=1"
