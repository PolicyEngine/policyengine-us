from policyengine_us.model_api import *


class in_ccdf_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Indiana CCDF family size"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(~spm_unit.members("in_ccdf_is_outside_family", period))
