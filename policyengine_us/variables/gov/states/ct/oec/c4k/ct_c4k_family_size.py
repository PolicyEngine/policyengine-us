from policyengine_us.model_api import *


class ct_c4k_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Connecticut Care 4 Kids family size"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-03"

    def formula(spm_unit, period, parameters):
        # Preserve a supplied size even when only some people are listed.
        excluded = spm_unit.sum(~spm_unit.members("ct_c4k_member", period))
        return max_(0, spm_unit("spm_unit_size", period.this_year) - excluded)
