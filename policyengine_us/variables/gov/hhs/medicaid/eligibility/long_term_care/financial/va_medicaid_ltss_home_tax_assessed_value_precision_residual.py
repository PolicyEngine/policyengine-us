from policyengine_us.model_api import *


class va_medicaid_ltss_home_tax_assessed_value_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for VA home tax-assessed value"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "va_medicaid_ltss_home_tax_assessed_value so cent-exact home-equity "
        "boundaries above $131,072 are preserved."
    )
