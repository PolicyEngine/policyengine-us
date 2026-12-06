from policyengine_us.model_api import *


class investment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Miscellaneous investment fees and expenses"
    documentation = """
    Non-interest expenses directly connected with producing investment income
    that are classified as miscellaneous itemized deductions, such as brokerage
    fees. Report separately allowed expenses such as depreciation or depletion in
    allowed_non_miscellaneous_investment_expenses.
    """
    unit = USD
    definition_period = YEAR
    reference = [
        "https://www.irs.gov/pub/irs-prior/f4952--2017.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=4",
    ]
