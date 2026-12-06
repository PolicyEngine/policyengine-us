from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual(
    Variable
):
    value_type = float
    entity = Person
    label = "Precision residual for couple countable resources at first institutionalization"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Internal float32-to-float64 precision residual for "
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization "
        "so exact cents above float32's $131,072 boundary (such as $150,000.02 "
        "in Massachusetts or $300,000.10 in 50%-snapshot states) survive "
        "through the CSRA resource eligibility comparison."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
