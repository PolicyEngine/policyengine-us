from policyengine_us.model_api import *


class me_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Maine TANF assistance unit size"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section F(1)(a), PDF pages 33-34
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=33"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        member = spm_unit.members("me_tanf_is_assistance_unit_member", period)
        return size - spm_unit.sum(~member)
