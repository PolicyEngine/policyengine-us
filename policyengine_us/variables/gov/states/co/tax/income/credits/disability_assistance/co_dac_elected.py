from policyengine_us.model_api import *


class co_dac_elected(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Colorado Disability Assistance Credit elected instead of the property tax, rent and heat rebate"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.CO
    reference = (
        "https://leg.colorado.gov/laws/session-laws/HB24-1268/475/download#page=8"
    )
