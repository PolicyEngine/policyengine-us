from policyengine_us.model_api import *


def msp_meets_income_limit(person, period, parameters, tier):
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    fpg = person("msp_fpg", period)
    income = person("msp_countable_income", period)
    ma = parameters(period).gov.states.ma.hhs.msp
    state = person.household("state_code", period)
    disregard = where(state == StateCode.MA, ma.income_disregard_fpl_rate, 0)
    limit = fpg * (p[tier].fpl_limit + disregard)
    ny = parameters(period).gov.states.ny.hhs.msp.income_limit
    # New York subsumes SLMB into QMB for determinations from January 2023.
    ny_rate = ny.qi if tier == "qi" else ny.qmb
    ny_expanded = (state == StateCode.NY) & (ny_rate > 0)
    limit = where(ny_expanded, np.ceil(fpg * ny_rate), limit)
    # QMB includes the upper bound everywhere. MassHealth includes it for
    # SLMB and QI as well from its January 2020 expansion.
    inclusive = (tier == "qmb") | (disregard > 0) | ny_expanded
    result = where(inclusive, income <= limit, income < limit)
    # DC grants QMB throughout the expanded band. All three cumulative
    # comparisons use the same ceiling, including the Part B premium test.
    dc_rate = parameters(period).gov.states.dc.dhcf.msp.qmb_income_limit
    return where((state == StateCode.DC) & (dc_rate > 0), income <= fpg * dc_rate, result)
