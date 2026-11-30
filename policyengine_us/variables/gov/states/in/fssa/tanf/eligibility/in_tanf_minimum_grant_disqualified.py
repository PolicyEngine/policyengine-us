from policyengine_us.model_api import *


class in_tanf_minimum_grant_disqualified(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Disqualified from the Indiana TANF minimum grant"
    documentation = (
        "Whether a sanction, voluntary quit penalty, or fiscal penalty "
        "disqualifies the family from the Indiana TANF minimum grant."
    )
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42"
