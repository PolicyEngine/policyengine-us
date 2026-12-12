from policyengine_us.model_api import *


class hud_voucher_bedrooms_was_reported(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Whether the household reported HUD voucher bedroom count"
    hidden_input = True
    reference = "https://www.law.cornell.edu/cfr/text/24/982.505#c_1"
