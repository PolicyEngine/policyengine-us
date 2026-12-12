from policyengine_us.model_api import *


class medicaid_ltss_earned_income_deposited_to_qit_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for Medicaid LTSS earned income deposited to QIT"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 residual populated by "
        "ltss_mn_inputs preprocessing so high-value earned QIT deposits "
        "retain exact cent precision when subtracted from high-value gross "
        "earned income."
    )
