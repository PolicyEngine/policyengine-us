from policyengine_us.model_api import *


class va_tanf_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Virginia TANF assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=8"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        excluded = spm_unit.sum(~spm_unit.members("va_tanf_unit_member", period))
        return max_(size - excluded, 0)
