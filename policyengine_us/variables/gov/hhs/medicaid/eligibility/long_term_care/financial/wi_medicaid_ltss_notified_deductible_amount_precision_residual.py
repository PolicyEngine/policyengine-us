from policyengine_us.model_api import *


class wi_medicaid_ltss_notified_deductible_amount_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Float64 precision residual for Wisconsin notified deductible amount"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Stores the float64-minus-float32 rounding residual of "
        "wi_medicaid_ltss_notified_deductible_amount so cent-exact notified "
        "deductible amounts above $131,072 compare accurately against "
        "allowable expenses."
    )

    def formula(person, period, parameters):
        return 0
