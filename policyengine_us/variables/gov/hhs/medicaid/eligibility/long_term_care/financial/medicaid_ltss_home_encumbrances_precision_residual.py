from policyengine_us.model_api import *


class medicaid_ltss_home_encumbrances_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for Medicaid LTSS home encumbrances"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 residual populated by "
        "ltss_mn_inputs preprocessing so home encumbrances above $131,072 "
        "(such as $299,999.99) retain exact cent precision in "
        "medicaid_ltss_home_equity_eligible."
    )
