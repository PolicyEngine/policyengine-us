from policyengine_us.model_api import *


class medicaid_ltss_csra_override(Variable):
    value_type = float
    entity = Person
    label = "Internal sparse per-person override for medicaid_ltss_csra"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal sparse per-person override populated when a situation "
        "supplies direct medicaid_ltss_csra for a subset of people, so "
        "unsupplied couples still compute their statutory CSRA."
    )
