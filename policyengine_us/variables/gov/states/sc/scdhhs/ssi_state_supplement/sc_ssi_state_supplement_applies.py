from policyengine_us.model_api import *


class sc_ssi_state_supplement_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = True
    label = "Applies for or receives South Carolina OSS"
    documentation = (
        "Set to false for a resident who does not apply or receive OSS. "
        "Facility residents are assumed to apply when this input is omitted."
    )
    reference = "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29"
