from policyengine_us.model_api import *


class wi_medicaid_ltss_private_pay_cost_of_care_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Float64 precision residual for wi_medicaid_ltss_private_pay_cost_of_care"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 residual captured during situation "
        "preprocessing for wi_medicaid_ltss_private_pay_cost_of_care."
    )

    def formula(person, period, parameters):
        return 0
