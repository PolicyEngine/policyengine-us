from policyengine_us.model_api import *


class medicaid_ltss_csra_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for Medicaid LTSS CSRA override"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal carrier storing the float64-minus-float32 residual when "
        "medicaid_ltss_csra is directly supplied above $131,072 so exact-cent "
        "transfer caps (e.g. $150,000.02) are preserved without float32 drift."
    )

    def formula(person, period, parameters):
        return 0
