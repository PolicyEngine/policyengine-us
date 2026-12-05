from policyengine_us.model_api import *


class ut_medicaid_ltss_private_pay_rate_precision_residual(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Utah Medicaid LTSS private-pay rate precision residual"
    documentation = (
        "Internal float64 minus float32 rounding residual for "
        "ut_medicaid_ltss_private_pay_rate so exact cent equality boundaries "
        "above $131,072 are preserved."
    )
    default_value = 0
