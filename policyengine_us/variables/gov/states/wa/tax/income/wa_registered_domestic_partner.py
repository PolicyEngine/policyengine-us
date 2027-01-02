from policyengine_us.model_api import *


class wa_registered_domestic_partner(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Washington registered domestic partners filing separate Washington returns"
    definition_period = YEAR
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.120"
