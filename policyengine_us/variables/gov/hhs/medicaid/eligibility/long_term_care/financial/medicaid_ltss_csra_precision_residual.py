from policyengine_us.model_api import *


class medicaid_ltss_csra_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 residual for direct LTSS CSRA override"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Month-scoped float64-minus-float32 precision residual for direct "
        "medicaid_ltss_csra overrides above $131,072 so pathway routing and "
        "the CSRA resource gate agree on exact cents."
    )

    def formula(person, period, parameters):
        return 0
