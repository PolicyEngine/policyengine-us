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
    # and misplace an applicant exactly at a MassHealth limit.
    annual = np.round(fpg.astype(float) * MONTHS_IN_YEAR, 2)
    expanded_limit = annual * (p[tier].fpl_limit + disregard) / MONTHS_IN_YEAR
    limit = where(disregard > 0, expanded_limit, fpg * p[tier].fpl_limit)
    ny = parameters(period).gov.states.ny.hhs.msp.income_limit
    # New York subsumes SLMB into QMB for determinations from January 2023.
    ny_rate = ny.qi if tier == "qi" else ny.qmb
    ny_expanded = (state == StateCode.NY) & (ny_rate > 0)
    limit = where(ny_expanded, fpg * ny_rate, limit)
    # QMB includes the upper bound everywhere. New York's statute includes it
    # for QI as well. Massachusetts disregards a share of the guideline and
    # keeps the federal "less than" ceilings for SLMB and QI.
    if tier == "qmb":
        return income <= limit
    return where(ny_expanded, income <= limit, income < limit)
