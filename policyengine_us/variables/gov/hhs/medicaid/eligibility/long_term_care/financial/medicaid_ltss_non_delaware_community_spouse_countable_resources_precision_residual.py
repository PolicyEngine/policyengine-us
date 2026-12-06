from policyengine_us.model_api import *


class medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual(
    Variable
):
    value_type = float
    entity = Person
    label = (
        "Medicaid LTSS external community spouse countable resources precision residual"
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured for "
        "medicaid_ltss_non_delaware_community_spouse_countable_resources, "
        "isolated from direct medicaid_ltss_community_spouse_countable_resources "
        "overrides so shadowed upstream inputs cannot overwrite direct-override "
        "residuals."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
