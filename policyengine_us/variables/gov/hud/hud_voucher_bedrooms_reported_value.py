from policyengine_us.model_api import *


class hud_voucher_bedrooms_reported_value(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Reported HUD voucher bedroom count"
    hidden_input = True
    reference = "https://www.law.cornell.edu/cfr/text/24/982.505#c_1"
