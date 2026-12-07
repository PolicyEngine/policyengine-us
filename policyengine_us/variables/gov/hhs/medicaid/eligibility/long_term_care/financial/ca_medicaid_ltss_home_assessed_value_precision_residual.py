from policyengine_us.model_api import *


class ca_medicaid_ltss_home_assessed_value_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for CA home assessed value"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "ca_medicaid_ltss_home_assessed_value so cent-exact home-equity "
        "boundaries above $131,072 (such as $1,130,000.01) are preserved."
    )
