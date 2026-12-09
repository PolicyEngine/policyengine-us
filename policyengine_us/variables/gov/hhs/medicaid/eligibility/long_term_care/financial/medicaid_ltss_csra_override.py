from policyengine_us.model_api import *


class medicaid_ltss_csra_override(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS CSRA dollar override"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Independent per-person CSRA input. In Rhode Island, a nonnegative "
        "alias takes precedence over canonical dollar input for the resource test. "
        "The exact-cent input retains precedence."
    )
