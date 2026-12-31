from policyengine_us.model_api import *


class farm_operations_income_would_be_qualified(Variable):
    value_type = bool
    entity = Person
    label = "Farm operations income would be qualified"
    documentation = (
        "Whether farm operations income would be considered qualified business income."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#c-3-A"
    default_value = True
