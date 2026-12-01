from policyengine_us.model_api import *


class nj_wfnj_eligible_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New Jersey WFNJ eligible assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=52"  # N.J.A.C. 10:90-2.8(a)2-4

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        immigration_eligible = person("nj_wfnj_immigration_status_eligible", period)
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return spm_unit.sum(immigration_eligible & ~receives_ssi)
