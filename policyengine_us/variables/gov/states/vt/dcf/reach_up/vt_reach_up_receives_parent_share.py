from policyengine_us.model_api import *


class vt_reach_up_receives_parent_share(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Receives a Vermont Reach Up parent share payment this month"
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56"

    def formula(spm_unit, period, parameters):
        # A reported payment exempts only the month of receipt.
        return False
