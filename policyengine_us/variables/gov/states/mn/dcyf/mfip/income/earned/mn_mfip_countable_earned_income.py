from policyengine_us.model_api import *


class mn_mfip_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable earned income for benefit calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.03#stat.256P.03.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.mfip.income.earned_income_disregard
        member_earnings = spm_unit.members(
            "mn_mfip_earned_income_after_flat_disregard", period
        )
        return max_(spm_unit.sum(member_earnings), 0) * (1 - p.rate)
