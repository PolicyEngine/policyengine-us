from policyengine_us.model_api import *


class medicaid_ltss_individual_countable_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 residual for LTSS individual countable income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped float64-minus-float32 precision residual for explicit "
        "medicaid_ltss_individual_countable_income overrides."
    )

    def formula(person, period, parameters):
        return 0
