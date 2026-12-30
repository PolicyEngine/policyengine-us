from policyengine_us.model_api import *


class ks_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Kansas CCAP family size"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/Current/keesm4400.htm#4410"

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        outside = spm_unit.members("ks_ccap_is_outside_case", period)
        return max_(size - spm_unit.sum(outside), 1)
