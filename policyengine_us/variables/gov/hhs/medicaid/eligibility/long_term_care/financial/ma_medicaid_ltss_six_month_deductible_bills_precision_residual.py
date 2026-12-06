from policyengine_us.model_api import *


class ma_medicaid_ltss_six_month_deductible_bills_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts Medicaid LTSS six-month deductible bills float64 precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float32 residual storing (float64_input - float32_input) for "
        "ma_medicaid_ltss_six_month_deductible_bills so exact cent boundaries "
        "above $131,072 (130 CMR 520.032(A)) are preserved without float32 drift."
    )

    def formula(person, period, parameters):
        return 0
