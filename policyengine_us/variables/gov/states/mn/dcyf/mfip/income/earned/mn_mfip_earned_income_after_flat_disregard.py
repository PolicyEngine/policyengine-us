from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._yearly_countable_income import (
    parents_farm_profit,
)


class mn_mfip_earned_income_after_flat_disregard(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP earnings after exclusions and the flat disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.01#stat.256P.01.3",
        "https://www.revisor.mn.gov/statutes/cite/256P.03#stat.256P.03.2",
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
    )
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        p = parameters(period)
        disregard = p.gov.states.mn.dcyf.mfip.income.earned_income_disregard
        gross = person("tanf_gross_earned_income", period)
        # A different total for this earner already includes the farm.
        listed = add(person, period, p.gov.hhs.tanf.cash.income.sources.earned)
        own_total = np.abs(gross - listed) >= 0.01
        # Average taxable profit over twelve months (256P.05, subd. 2).
        farm = parents_farm_profit(person, period) / MONTHS_IN_YEAR
        gross = gross + where(own_total, 0, farm)
        exempt = person("mn_mfip_has_exempt_student_earnings", period)
        earnings = where(exempt, 0, gross)
        # A wage earner can use the flat disregard only up to their own earnings.
        return earnings - min_(max_(earnings, 0), disregard.flat_amount)
