from policyengine_us.model_api import *


class ms_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Mississippi TANF assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=969"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        in_case = spm_unit.members("ms_tanf_is_assistance_unit_member", period)
        return max_(size - spm_unit.sum(~in_case), 0)
