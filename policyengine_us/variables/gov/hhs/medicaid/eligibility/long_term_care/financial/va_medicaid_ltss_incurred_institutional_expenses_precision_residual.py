from policyengine_us.model_api import *


class va_medicaid_ltss_incurred_institutional_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Virginia Medicaid LTSS incurred institutional expenses precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured when "
        "va_medicaid_ltss_incurred_institutional_expenses is supplied above "
        "float32 exact-cent range ($131,072), preserving exact cent boundary "
        "comparisons in Virginia medically needy spenddown."
    )
