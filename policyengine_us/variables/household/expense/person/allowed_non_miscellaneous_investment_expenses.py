from policyengine_us.model_api import *


class allowed_non_miscellaneous_investment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Allowed nonmiscellaneous investment expenses"
    unit = USD
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=4"
    documentation = """
    Allowed non-interest deductions directly connected with producing investment
    income, such as depreciation and depletion, outside the miscellaneous
    itemized deduction. Exclude expenses taken into account under the
    section 469 passive-activity rules.
    """
