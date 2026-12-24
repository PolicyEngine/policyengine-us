from policyengine_us.model_api import *


class medicaid_ltss_home_ownership_share_numerator_explicit_marker(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS rational home ownership numerator explicit marker"
    documentation = (
        "Internal marker populated during situation preprocessing to distinguish "
        "explicit per-person medicaid_ltss_home_ownership_share_numerator entries "
        "(1) from omitted peers padded with the published default -1 (0), without "
        "mutating public numerator outputs."
    )
    default_value = 0
