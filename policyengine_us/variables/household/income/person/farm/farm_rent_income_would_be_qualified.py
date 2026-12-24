from policyengine_us.model_api import *


class farm_rent_income_would_be_qualified(Variable):
    value_type = bool
    entity = Person
    label = "Farm rent income would be qualified"
    documentation = (
        "Whether farm rental income would be considered qualified business income."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#c-3-A"
    default_value = True
