from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for direct Medicaid LTSS gross unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured for direct "
        "medicaid_ltss_gross_unearned_income inputs and overrides, isolated from "
        "medicaid_ltss_reported_gross_unearned_income residuals."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"
