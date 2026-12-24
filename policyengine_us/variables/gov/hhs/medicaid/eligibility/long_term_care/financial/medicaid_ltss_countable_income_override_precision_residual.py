from policyengine_us.model_api import *


class medicaid_ltss_countable_income_override_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Internal float64 precision residual for companion countable income override"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "medicaid_ltss_countable_income_override inputs so companion and direct "
        "countable-income overrides on the same row preserve independent cents."
    )

    def formula(person, period, parameters):
        return 0
