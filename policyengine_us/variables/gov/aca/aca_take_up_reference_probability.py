from policyengine_us.model_api import *


class aca_take_up_reference_probability(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA Marketplace take-up reference probability"
    documentation = (
        "Calibrated reference-year take-up probability in [0, 1] paired with "
        "aca_take_up_draw so that (aca_take_up_draw < "
        "aca_take_up_reference_probability) reproduces reference-year "
        "subsidized Marketplace take-up when benchmark net premiums match "
        "reference-year prices."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = 1.0
