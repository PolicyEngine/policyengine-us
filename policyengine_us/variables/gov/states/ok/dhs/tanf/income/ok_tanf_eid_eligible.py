from policyengine_us.model_api import *


class ok_tanf_eid_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF earned income disregard"
    documentation = (
        "Whether the members' combined earned income is within the cap. Before "
        "July 2020, the model applies the ordinary 50% disregard only then. "
        "From July 2020, the cap is one condition of the three-month disregard "
        "(ok_tanf_temporary_disregard_eligible)."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-31.1",
        # The income of somebody on SSI doesn't count: 2022 packet, item 15
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-31.1(a): EID applies when gross earned income <= $2,064
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        gross_earned = spm_unit.sum(
            member * person("ok_tanf_gross_earned_income_person", period)
        )
        p = parameters(period).gov.states.ok.dhs.tanf.income
        return gross_earned <= p.disregard.cap
