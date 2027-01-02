from policyengine_us.model_api import *


class mt_401k_excluded_rollover(Variable):
    value_type = float
    entity = Person
    label = "Montana nontaxable rollover included in tax-exempt 401(k) distributions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=45"
