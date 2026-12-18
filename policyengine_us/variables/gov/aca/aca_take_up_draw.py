from policyengine_us.model_api import *


class aca_take_up_draw(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA Marketplace take-up latent draw"
    documentation = (
        "Rank-calibrated latent uniform draw in [0, 1) used by "
        "effective_takes_up_aca for price-responsive subsidized ACA "
        "Marketplace take-up. A negative sentinel value (default -1.0) "
        "disables price-responsive adjustment for the tax unit and falls "
        "back identically to static takes_up_aca_if_eligible."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = -1.0
