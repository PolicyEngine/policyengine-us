from policyengine_us.model_api import *


class mt_other_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Montana other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    documentation = (
        "Montana other subtractions reported on Form 2, Schedule I, "
        "Line 21 (Other subtractions; line 23 in 2024), entered as a positive amount. "
        "Do not include interest exemptions, tuition subtractions, old age/disability exclusions, "
        "the military retirement and survivor benefit exemption (Form WMRE), "
        "federal deductions, or state tax refunds, which PolicyEngine computes separately. "
        "For a saved entry that includes Form WMRE, report the included amount in "
        "mt_military_retirement_exemption_in_other_subtractions, or remove that "
        "amount from the saved entry. Keep unrelated manual subtractions."
    )
    reference = "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=27"
