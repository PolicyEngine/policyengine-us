from policyengine_us.model_api import *


class ak_atap_own_support(Variable):
    value_type = float
    default_value = -1
    entity = Person
    label = "Documented monthly Alaska ATAP own support allowance"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.465&secEnd=7.45.465"
    documentation = (
        "Enter the case allowance for the excluded spouse, including the "
        "applicable need standard if supporting dependents outside the unit. "
        "The default of -1 uses the published amount when available."
    )
