from policyengine_us.model_api import *


class medicaid_ltss_mmmna_override_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for MMMNA override"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for explicit "
        "medicaid_ltss_mmmna_override values, isolated from direct "
        "medicaid_ltss_mmmna inputs."
    )

    def formula(person, period, parameters):
        return 0
