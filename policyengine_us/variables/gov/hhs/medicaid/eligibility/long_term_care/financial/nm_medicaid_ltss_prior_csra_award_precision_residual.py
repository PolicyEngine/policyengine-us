from policyengine_us.model_api import *


class nm_medicaid_ltss_prior_csra_award_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for New Mexico prior CSRA award"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = 0.0
    documentation = (
        "Internal float32 residual (exact float64 input minus its IEEE-754 "
        "float32 value) populated by situation preprocessing and input "
        "synchronization so New Mexico prior CSRA awards above $131,072 "
        "preserve exact one-cent boundaries."
    )
