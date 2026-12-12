from policyengine_us.model_api import *


def msp_meets_income_limit(person, period, parameters, tier):
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    fpg = person("msp_fpg", period)
    income = person("msp_countable_income", period)
    ma = parameters(period).gov.states.ma.hhs.msp
    is_ma = person.household("state_code", period) == StateCode.MA
    disregard = where(is_ma, ma.income_disregard_fpl_rate, 0)
    limit = fpg * (p[tier].fpl_limit + disregard)
    # QMB includes the upper bound everywhere. MassHealth includes it for
    # SLMB and QI as well from its January 2020 expansion.
    if tier == "qmb":
        return income <= limit
    return where(disregard > 0, income <= limit, income < limit)
