from policyengine_us.model_api import *


class mt_eitc_montana_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana earned income on Form 2 Worksheet A line 4"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "From 2024, enter the full Montana earned income on Worksheet A line 4. "
        "Part-year residents enter earnings earned in Montana while resident. "
        "Enrolled tribal members living on their tribe's reservation can also "
        "enter line 4. Zero is a valid amount. A negative or missing entry "
        "leaves the automatic credit calculation in place."
    )
    reference = "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=14"

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(-1)
