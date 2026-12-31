from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    ma_msp_annual_limit,
)


def msp_tier_limits(person, period, parameters, *, before_medicaid=False):
    """Return the three independent MSP upper-limit tests for a month."""
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    state = person.household("state_code_str", period)
    limits = p.state_fpl_limit
    inclusive = limits.includes_upper_limit[state]

    # Recover annual cents before comparing. Monthly float32 values can
    # otherwise put an income exactly at the limit on the wrong side.
    income = np.round(
        person("msp_countable_income", period).astype(float) * MONTHS_IN_YEAR, 2
    )
    fpg = np.round(person("msp_fpg", period).astype(float) * MONTHS_IN_YEAR, 2)
    masshealth = (state == "MA") & (limits.qmb.MA > 0)

    def annual_limit(tier):
        rate = max_(p[tier].fpl_limit, limits[tier][state])
        exact = np.round(fpg * rate, 2)
        if not np.any(masshealth):
            return exact
        return where(masshealth, ma_msp_annual_limit(fpg, rate), exact)

    qmb = annual_limit("qmb")
    slmb = annual_limit("slmb")
    within_slmb = where(inclusive, income <= slmb, income < slmb)

    # 42 USC 1396a(a)(10)(E)(iv) gives Medicaid priority over QI.
    # Keep the existing federal test during spend-down so that expanding
    # QI cannot remove the premium expense that establishes eligibility.
    if before_medicaid:
        within_qi = income < np.round(fpg * p.qi.fpl_limit, 2)
    else:
        qi = annual_limit("qi")
        within_qi = where(inclusive, income <= qi, income < qi)
    return income <= qmb, within_slmb, within_qi
