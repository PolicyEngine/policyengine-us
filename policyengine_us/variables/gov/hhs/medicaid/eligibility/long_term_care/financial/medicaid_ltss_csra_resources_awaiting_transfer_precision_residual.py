from policyengine_us.model_api import *


class medicaid_ltss_csra_resources_awaiting_transfer_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS CSRA resources awaiting transfer precision residual"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured for "
        "medicaid_ltss_csra_resources_awaiting_transfer to preserve cent-exact "
        "continuing-eligibility transfer-window subtraction above $131,072."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
