from policyengine_us.model_api import *


class ks_tanf_monthly_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Kansas TANF monthly assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/KEESM/Robo07-23/Robo_07_01_23/keesm4113.htm#4113"

    def formula(spm_unit, period, parameters):
        return spm_unit("ks_tanf_assistance_unit_size", period.this_year)

    def formula_2023_07_01(spm_unit, period, parameters):
        return spm_unit.sum(
            spm_unit.members("ks_tanf_is_monthly_assistance_unit_member", period)
        )
