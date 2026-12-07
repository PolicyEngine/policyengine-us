from policyengine_us.model_api import *


class il_medicaid_ltss_prior_csra_award_precision_residual(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Illinois Medicaid LTSS prior CSRA award precision residual"
    unit = USD
    default_value = 0
    documentation = (
        "Internal float64 precision residual for il_medicaid_ltss_prior_csra_award."
    )
