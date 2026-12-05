from policyengine_us.model_api import *


class la_medicaid_ltss_prior_csra_award_precision_residual(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Louisiana Medicaid LTSS prior CSRA award float64 precision residual"
    documentation = (
        "Internal float64-minus-float32 residual captured on input for "
        "la_medicaid_ltss_prior_csra_award above the float32 exact-cent ceiling."
    )
    unit = USD
    default_value = 0
