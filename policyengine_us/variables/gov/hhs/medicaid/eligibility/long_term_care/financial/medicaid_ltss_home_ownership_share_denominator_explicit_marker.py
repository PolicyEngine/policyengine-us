from policyengine_us.model_api import *


class medicaid_ltss_home_ownership_share_denominator_explicit_marker(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS rational home ownership denominator explicit marker"
    documentation = (
        "Internal marker populated during situation preprocessing to distinguish "
        "explicit per-person medicaid_ltss_home_ownership_share_denominator entries "
        "(1) from omitted peers padded with the published default 0 (0), without "
        "mutating public denominator outputs."
    )
    default_value = 0
