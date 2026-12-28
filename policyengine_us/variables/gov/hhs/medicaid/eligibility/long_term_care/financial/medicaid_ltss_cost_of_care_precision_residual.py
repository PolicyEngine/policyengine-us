from policyengine_us.model_api import *


class medicaid_ltss_cost_of_care_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for cost of care"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "medicaid_ltss_cost_of_care so cent-exact spenddown boundaries "
        "above $131,072 are preserved."
    )
