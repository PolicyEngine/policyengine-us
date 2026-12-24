from policyengine_us.model_api import *


class wi_medicaid_ltss_notified_monthly_countable_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin Medicaid LTSS notified monthly countable income float64 precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 residual captured for "
        "wi_medicaid_ltss_notified_monthly_countable_income inputs so cent-exact "
        "deductible recalculations are preserved above float32 cent precision."
    )

    def formula(person, period, parameters):
        return 0
