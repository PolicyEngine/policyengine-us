from policyengine_us.model_api import *


class ks_tanf_monthly_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Kansas TANF monthly assistance unit size"
    documentation = (
        "The number of people in the Kansas TANF assistance unit this month. "
        "The Kansas TANF tests and standard read this variable, not the yearly "
        "ks_tanf_assistance_unit_size."
    )
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/current/keesm4113.htm#4113"

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(
            spm_unit.members("ks_tanf_is_monthly_assistance_unit_member", period)
        )
