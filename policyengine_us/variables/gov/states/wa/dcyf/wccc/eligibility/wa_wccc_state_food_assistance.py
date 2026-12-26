from policyengine_us.model_api import *


class wa_wccc_state_food_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for or receiving Washington state food assistance for WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.802"
