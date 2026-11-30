from policyengine_us.model_api import *


class va_conformity_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia Schedule A conformity adjusted federal gross income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2"

    adds = ["adjusted_gross_income", "va_conformity_additions"]
    subtracts = ["va_conformity_subtractions"]
