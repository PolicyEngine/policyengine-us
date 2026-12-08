from policyengine_us.model_api import *


class medicaid_ltss_reported_gross_unearned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for reported gross unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "medicaid_ltss_reported_gross_unearned_income (and direct "
        "medicaid_ltss_gross_unearned_income inputs) so cent-exact boundaries "
        "above $131,072 are preserved without changing input schemas."
    )
