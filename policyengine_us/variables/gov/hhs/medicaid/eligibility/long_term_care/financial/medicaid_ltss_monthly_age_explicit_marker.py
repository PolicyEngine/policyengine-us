from policyengine_us.model_api import *


class medicaid_ltss_monthly_age_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for Medicaid LTSS monthly age"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set True for persons and months where monthly_age was "
        "explicitly supplied so sparse monthly_age inputs on one person never "
        "pad another adult with 0 while an explicit monthly_age=0 infant is "
        "preserved rather than overwritten by annual age's default of 40."
    )

    def formula(person, period, parameters):
        return False
