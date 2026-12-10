from policyengine_us.model_api import *


class mi_ccap_income_waived(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Michigan CDC income-waived eligibility group"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=15"
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("mi_ccap_child_income_waived", period))
