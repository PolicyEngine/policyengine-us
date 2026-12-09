from policyengine_us.model_api import *


class medicaid_ltss_csra_override(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS CSRA dollar override"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Independent per-person CSRA input. In Rhode Island's resource test, "
        "a nonnegative value takes precedence over a canonical "
        "medicaid_ltss_csra dollar input for the same person and month, and "
        "a nonnegative medicaid_ltss_csra_cents input takes precedence over "
        "this value: exact cents first, then this alias, then the canonical "
        "dollar amount."
    )
