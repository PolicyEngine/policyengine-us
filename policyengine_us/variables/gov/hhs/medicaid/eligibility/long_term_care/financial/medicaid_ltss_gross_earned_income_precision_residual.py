from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for direct Medicaid LTSS gross earned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured for direct "
        "medicaid_ltss_gross_earned_income inputs and overrides, isolated from "
        "medicaid_ltss_reported_gross_earned_income residuals."
    )
    reference = "https://www.ssa.gov/OP_Home/cfr20/416/416-0974.htm"
