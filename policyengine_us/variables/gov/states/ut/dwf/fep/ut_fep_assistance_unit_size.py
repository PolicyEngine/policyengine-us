from policyengine_us.model_api import *


class ut_fep_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Utah FEP assistance unit size"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-200-205",
        "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=143",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        excluded = spm_unit.members("ut_fep_left_out_for_ssi", period)
        return max_(spm_unit("spm_unit_size", period) - spm_unit.sum(excluded), 0)
