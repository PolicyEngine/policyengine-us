from policyengine_us.model_api import *


class medicaid_ltss_qit_adjusted_unearned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Internal float64 precision residual for direct QIT-adjusted unearned income"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for direct "
        "medicaid_ltss_qit_adjusted_unearned_income inputs."
    )

    def formula(person, period, parameters):
        return 0
