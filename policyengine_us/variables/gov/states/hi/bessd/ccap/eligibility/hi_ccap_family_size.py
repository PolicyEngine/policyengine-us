from policyengine_us.model_api import *


class hi_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Hawaii CCAP family size"
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9"

    def formula(spm_unit, period, parameters):
        # HAR 17-798.3-2. A caller can supply the actual program family size.
        member = spm_unit.members("hi_ccap_is_family_unit_member", period)
        excluded = spm_unit.sum(~member)
        return max_(spm_unit("spm_unit_size", period) - excluded, 1)
