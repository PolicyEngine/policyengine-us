from policyengine_us.model_api import *


class medicaid_ltss_home_market_value_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit medicaid_ltss_home_market_value input"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set when medicaid_ltss_home_market_value is "
        "explicitly supplied for a person and month, distinguishing an "
        "explicit $0 market appraisal from an omitted appraisal."
    )
