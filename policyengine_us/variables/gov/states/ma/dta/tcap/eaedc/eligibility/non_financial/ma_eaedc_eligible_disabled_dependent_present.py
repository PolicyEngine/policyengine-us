from policyengine_us.model_api import *


class ma_eaedc_eligible_disabled_dependent_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Disabled dependent present for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-340"

    def formula(spm_unit, period, parameters):
        return spm_unit.any(
            spm_unit.members("ma_eaedc_eligible_disabled_dependent", period)
        )
