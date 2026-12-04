from policyengine_us.model_api import *


class medicaid_ltss_countable_income_override_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for countable income override"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for explicit "
        "medicaid_ltss_countable_income_override values, isolated from direct "
        "medicaid_ltss_countable_income inputs."
    )

    def formula(person, period, parameters):
        return 0
