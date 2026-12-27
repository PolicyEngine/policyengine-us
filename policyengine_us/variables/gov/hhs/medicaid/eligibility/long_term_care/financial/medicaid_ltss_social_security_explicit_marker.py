from policyengine_us.model_api import *


class medicaid_ltss_social_security_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS annual social_security explicit input marker"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person marker indicating whether social_security was "
        "explicitly supplied for this person in this year, distinguishing an "
        "explicit $0 prior-year benefit (first-time entitlement with no COLA "
        "disregard under WI MEH § 15.3.35) from an omitted prior-year benefit."
    )

    def formula(person, period, parameters):
        return False
