from policyengine_us.model_api import *


class ok_tanf_has_adult(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF assistance unit includes an adult"
    definition_period = MONTH
    # PDF pages 5, 26
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=5"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("ok_tanf_is_payable_adult", period))
