from policyengine_us.model_api import *


class in_ccdf_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Indiana CCDF family size"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        outside = spm_unit.members("in_ccdf_is_outside_family", period)
        return max_(size - spm_unit.sum(outside), 1)
