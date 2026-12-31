from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_annual_income,
    msp_annual_income_limit,
)


def msp_tier_limits(person, period, parameters, *, before_medicaid=False):
    """Return the three independent MSP upper-limit tests for a month."""
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    state = person.household("state_code_str", period)
    limits = p.state_fpl_limit
    inclusive = limits.includes_upper_limit[state]

    # Recover annual amounts before comparing. Monthly float32 values can
    # otherwise put an income exactly at the limit on the wrong side.
    income = msp_annual_income(person, period)

    def limit(fpl_limit):
        return msp_annual_income_limit(person, period, fpl_limit)

    qmb = limit(max_(p.qmb.fpl_limit, limits.qmb[state]))
    slmb = limit(max_(p.slmb.fpl_limit, limits.slmb[state]))
    within_slmb = where(inclusive, income <= slmb, income < slmb)

    # 42 USC 1396a(a)(10)(E)(iv) gives Medicaid priority over QI.
    # Keep the existing federal test during spend-down so that expanding
    # QI cannot remove the premium expense that establishes eligibility.
    if before_medicaid:
        within_qi = income < limit(p.qi.fpl_limit)
    else:
        qi = limit(max_(p.qi.fpl_limit, limits.qi[state]))
        within_qi = where(inclusive, income <= qi, income < qi)
    return income <= qmb, within_slmb, within_qi
