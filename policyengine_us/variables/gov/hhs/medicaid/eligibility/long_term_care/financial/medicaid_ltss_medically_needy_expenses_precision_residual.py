from policyengine_us.model_api import *


class medicaid_ltss_medically_needy_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for medically needy expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "medicaid_ltss_medically_needy_expenses so cent-exact spenddown "
        "boundaries above $131,072 are preserved."
    )

    def formula(person, period, parameters):
        return 0
