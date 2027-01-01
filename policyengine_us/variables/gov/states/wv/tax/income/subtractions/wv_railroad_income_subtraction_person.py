from policyengine_us.model_api import *


class wv_railroad_income_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "West Virginia railroad income subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WV
    documentation = (
        "Enter only this person's federally taxable railroad receipts deducted "
        "on Schedule M line 40, including taxable railroad unemployment. "
        "Include them in federal income and omit them from wv_other_subtractions. "
        "An amount entered there for an earlier year also counts in later years. "
        "For the first year with an amount here, enter there what is left without "
        "the railroad receipts. Enter 0 here for the first year without them."
    )
    # PDF pages 5-6, 29-30
    reference = "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=5"
