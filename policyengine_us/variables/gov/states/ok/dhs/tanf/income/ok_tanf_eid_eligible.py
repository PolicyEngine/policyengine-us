from policyengine_us.model_api import *


class ok_tanf_eid_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF earned income disregard"
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-31.1(a): EID applies when gross earned income <= $2,064
        earnings = spm_unit.members("tanf_gross_earned_income", period)
        receives_ssi = spm_unit.members("ok_tanf_receives_ssi", period)
        gross_earned = spm_unit.sum(where(receives_ssi, 0, earnings))
        p = parameters(period).gov.states.ok.dhs.tanf.income
        return gross_earned <= p.disregard.cap
