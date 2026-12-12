from policyengine_us.model_api import *


class medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit monthly input marker for medicaid_ltss_is_ssi_regularly_attending_student"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set by LTSS input preprocessing when a person "
        "explicitly supplies medicaid_ltss_is_ssi_regularly_attending_student "
        "for a given month, so an explicit monthly False overrides the annual "
        "is_full_time_student fallback without leaking into unspecified months."
    )

    def formula(person, period, parameters):
        return False
