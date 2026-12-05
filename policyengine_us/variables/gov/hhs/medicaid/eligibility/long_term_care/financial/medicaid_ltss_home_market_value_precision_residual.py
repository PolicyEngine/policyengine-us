from policyengine_us.model_api import *


class medicaid_ltss_home_market_value_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS home market value precision residual"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal double-float residual (float64 value minus float32 quantization) "
        "populated during situation preprocessing and set_input so high-dollar "
        "home market values (such as $752,000.01 or $858,000.01) preserve exact "
        "cent fidelity through PolicyEngine Core's float32 storage and dump/restore."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#f"
