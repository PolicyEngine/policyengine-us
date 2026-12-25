from policyengine_us.model_api import *


def countable_earnings_by_member(person, period, parameters):
    p = parameters(period).gov.states.mn.dcyf.mfip.income.earned_income_disregard
    gross_earnings = person("tanf_gross_earned_income", period)
    return max_(gross_earnings - p.flat_amount, 0) * (1 - p.rate)


class mn_mfip_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP countable earned income for benefit calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.03#stat.256P.03.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.7",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(
            countable_earnings_by_member(spm_unit.members, period, parameters)
        )
