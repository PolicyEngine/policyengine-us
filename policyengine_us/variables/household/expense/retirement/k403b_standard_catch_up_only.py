from policyengine_us.model_api import *


class k403b_standard_catch_up_only(Variable):
    value_type = bool
    entity = Person
    label = "403(b) offers only the ordinary age catch-up"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Select if this plan offers the ordinary age catch-up but omits the "
        "higher amount for ages 60 through 63. This limits traditional and "
        "Roth deferrals together without changing the shared federal limit."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s414/#v"
