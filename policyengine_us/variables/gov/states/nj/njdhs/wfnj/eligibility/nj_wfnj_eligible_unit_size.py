from policyengine_us.model_api import *


class nj_wfnj_eligible_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New Jersey WFNJ eligible assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=52"  # N.J.A.C. 10:90-2.8(a)2-4

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        in_unit = spm_unit.members("nj_wfnj_unit_member", period)
        return max_(size - spm_unit.sum(~in_unit), 0)
