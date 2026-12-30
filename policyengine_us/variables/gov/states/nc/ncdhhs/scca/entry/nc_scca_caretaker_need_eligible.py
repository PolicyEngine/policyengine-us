from policyengine_us.model_api import *


class nc_scca_caretaker_need_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "At least one child has an NC SCCA need through their caretakers"
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        return spm_unit.any(
            spm_unit.members("nc_scca_child_caretaker_need_eligible", period)
        )
