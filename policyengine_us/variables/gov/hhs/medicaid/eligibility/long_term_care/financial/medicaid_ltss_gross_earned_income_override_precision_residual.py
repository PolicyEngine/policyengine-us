from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income_override_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for direct Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Float64-minus-float32 precision residual captured for direct "
        "medicaid_ltss_gross_earned_income overrides so a month-scoped direct "
        "gross override never overwrites or leaks into another month's "
        "reported gross earned residual."
    )

    def formula(person, period, parameters):
        return 0
