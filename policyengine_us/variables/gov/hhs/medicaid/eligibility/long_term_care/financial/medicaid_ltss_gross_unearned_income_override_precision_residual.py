from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_override_precision_residual(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS gross unearned income override float64 precision residual"
    documentation = (
        "Internal float64-minus-float32 residual captured on input for "
        "medicaid_ltss_gross_unearned_income_override above the float32 exact-cent ceiling."
    )
    unit = USD
    default_value = 0
