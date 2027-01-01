from policyengine_us.model_api import *


class second_business_qualified_income(Variable):
    value_type = float
    entity = Person
    label = "Qualified income of a second business"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Enter the second business's share of qualified_business_income, "
        "including a loss as a negative amount. Keep the total in that entry. "
        "Use only for businesses outside the specified service category. "
        "Leave zero for one business or aggregation under Reg. 1.199A-4. "
        "For three or more businesses, the entered share and the remainder "
        "each represent a group sharing one limit."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#b-2"
