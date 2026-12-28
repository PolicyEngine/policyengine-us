from policyengine_us.model_api import *


class is_separated(Variable):
    value_type = bool
    entity = Person
    label = "Separated"
    documentation = (
        "Whether a married person lives apart from their spouse. "
        "Leave this out for someone who has never married."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s7703/"
