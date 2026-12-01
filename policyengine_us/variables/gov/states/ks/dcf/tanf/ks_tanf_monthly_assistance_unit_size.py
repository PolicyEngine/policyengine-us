from policyengine_us.model_api import *


class ks_tanf_monthly_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Kansas TANF monthly assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        # PDF pages 23 and 34.
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=23"
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(
            spm_unit.members("ks_tanf_is_monthly_assistance_unit_member", period)
        )
