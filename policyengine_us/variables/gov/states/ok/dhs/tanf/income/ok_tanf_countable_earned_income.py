from policyengine_us.model_api import *


class ok_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
        # The income of somebody on SSI doesn't count: 2022 packet, item 15
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # NOTE: OAC 340:10-3-31.1 also provides a 3-month EID period where
        # 100% of earned income is excluded. This applies once per rolling
        # 12-month period when a recipient obtains employment. This 100%
        # disregard is not currently implemented.

        p = parameters(period).gov.states.ok.dhs.tanf.income

        # Sum person-level earned income after work expense
        # Per OAC 340:10-3-33(a): $120 for <30 hrs/week, $240 for 30+ hrs/week
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        after_work_expense = spm_unit.sum(
            member * person("ok_tanf_earned_income_after_work_expense_person", period)
        )

        # Apply 50% EID if eligible (gross earned <= $2,064)
        eid_eligible = spm_unit("ok_tanf_eid_eligible", period)
        disregard_amount = where(
            eid_eligible,
            after_work_expense * p.disregard.rate,
            0,
        )
        return max_(after_work_expense - disregard_amount, 0)
