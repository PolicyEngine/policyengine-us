from policyengine_us.model_api import *


class medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual(
    Variable
):
    value_type = float
    entity = Person
    label = "External community spouse LTSS countable resources precision residual"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal double-float residual (float64 value minus float32 quantization) "
        "populated during situation preprocessing and set_input so high-dollar "
        "external community-spouse resource inputs preserve exact cent fidelity "
        "through PolicyEngine Core's float32 storage and dump/restore."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
