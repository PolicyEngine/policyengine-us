from policyengine_us.model_api import *


class va_medicaid_ltss_prior_period_unpaid_medical_bills_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Virginia Medicaid LTSS prior-period unpaid medical bills precision residual"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "va_medicaid_ltss_prior_period_unpaid_medical_bills."
    )
