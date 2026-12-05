from policyengine_us.model_api import *


class medicaid_ltss_state_local_needs_based_assistance_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Medicaid LTSS state/local needs-based assistance float64 precision residual"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal companion variable storing the float64-minus-float32 "
        "rounding residual of medicaid_ltss_state_local_needs_based_assistance "
        "so large state/local assistance exclusions (> $131,072) retain exact "
        "cent precision at categorical and medically needy thresholds. Resets "
        "to 0 in unspecified months so a single-month residual never carries forward."
    )

    def formula(person, period, parameters):
        return 0
