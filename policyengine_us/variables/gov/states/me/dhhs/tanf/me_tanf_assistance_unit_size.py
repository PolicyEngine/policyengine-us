from policyengine_us.model_api import *


class me_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Maine TANF assistance unit size"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        pregnancy_only = spm_unit("me_tanf_pregnancy_only", period)
        return where(pregnancy_only, 1, size)
