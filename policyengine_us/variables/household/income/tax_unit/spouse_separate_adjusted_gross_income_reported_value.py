from policyengine_us.model_api import *


class spouse_separate_adjusted_gross_income_reported_value(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Reported separately filing spouse AGI"
    hidden_input = True
    reference = "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=35"
