from policyengine_us.model_api import *


def msp_meets_income_limit(person, period, parameters, tier):
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    fpg = person("msp_fpg", period)
    income = person("msp_countable_income", period)
    ma = parameters(period).gov.states.ma.hhs.msp
    state = person.household("state_code", period)
    disregard = where(state == StateCode.MA, ma.income_disregard_fpl_rate, 0)
    # Recover the annual guideline before applying the expanded rate.
    # The stored monthly float32 value can round a recurring decimal down
    # and exclude an applicant exactly at the inclusive MassHealth limit.
    annual = np.round(fpg.astype(float) * MONTHS_IN_YEAR, 2)
    expanded_limit = annual * (p[tier].fpl_limit + disregard) / MONTHS_IN_YEAR
    limit = where(disregard > 0, expanded_limit, fpg * p[tier].fpl_limit)
    ny = parameters(period).gov.states.ny.hhs.msp.income_limit
    # New York subsumes SLMB into QMB for determinations from January 2023.
    ny_rate = ny.qi if tier == "qi" else ny.qmb
    ny_expanded = (state == StateCode.NY) & (ny_rate > 0)
    limit = where(ny_expanded, np.ceil(fpg * ny_rate), limit)
    # QMB includes the upper bound everywhere. MassHealth includes it for
    # SLMB and QI as well from its January 2020 expansion.
    if tier == "qmb":
        return income <= limit
    return where((disregard > 0) | ny_expanded, income <= limit, income < limit)
