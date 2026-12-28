from policyengine_us.model_api import *


class taxable_in_state_and_federal_public_pension_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9"
    label = "Taxable in-state and federal public pension income"
    adds = ["taxable_public_pension_income"]
    subtracts = ["other_state_public_pension_income"]
