from policyengine_us.model_api import *


class mt_military_retirement_exemption_in_other_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Form WMRE amount included in saved Montana other subtractions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "If a saved mt_other_subtractions entry includes a manually calculated "
        "Form WMRE exemption, enter the amount already included for this tax "
        "year. PolicyEngine removes the marked share when it uses the saved "
        "entry or carries it forward. A fresh entry uses only its own tax "
        "year's marker. Repeal removes marked amounts and sets the modeled "
        "exemption to zero."
    )
    reference = "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25"
    defined_for = StateCode.MT
