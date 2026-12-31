from policyengine_us.model_api import *


class home_equity(Variable):
    value_type = float
    entity = Person
    label = "Home equity"
    documentation = (
        "This person's share of equity in a primary residence. Enter 0 for "
        "zero equity. The model reserves negative zero for a missing entry."
    )
    default_value = -0.0
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
