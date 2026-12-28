from policyengine_us.model_api import *


class tn_medicaid_ltss_declined_csrma_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for Tennessee declined CSRMA"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = 0.0
    documentation = (
        "Internal float32 residual (exact float64 input minus its IEEE-754 "
        "float32 value) populated by situation preprocessing and input "
        "synchronization so Tennessee declined-CSRMA reductions above "
        "$131,072 preserve exact one-cent boundaries."
    )
