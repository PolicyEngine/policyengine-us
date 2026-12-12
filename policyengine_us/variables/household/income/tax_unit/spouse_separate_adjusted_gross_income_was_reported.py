from policyengine_us.model_api import *


class spouse_separate_adjusted_gross_income_was_reported(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Whether the household reported separately filing spouse AGI"
    hidden_input = True
    reference = "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=35"
