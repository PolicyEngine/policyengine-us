from policyengine_us.model_api import *


class medicaid_ltss_csra_resources_awaiting_transfer_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for Medicaid LTSS CSRA resources awaiting transfer"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = 0.0
    documentation = (
        "Internal float32 residual (exact float64 input minus its IEEE-754 "
        "float32 value) populated by situation preprocessing and input "
        "synchronization so continuing CSRA transfer subtractions above "
        "$131,072 preserve exact one-cent boundaries."
    )
