from policyengine_us.model_api import *


class medicaid_ltss_countable_resources_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Float64-minus-float32 precision residual for medicaid_ltss_countable_resources"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal precision residual capturing the float64-minus-float32 "
        "difference for direct medicaid_ltss_countable_resources or "
        "medicaid_ltss_individual_countable_resources inputs above $131,072."
    )

    def formula(person, period, parameters):
        return 0
