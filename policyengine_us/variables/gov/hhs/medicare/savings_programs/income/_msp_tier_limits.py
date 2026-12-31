from policyengine_us.model_api import *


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
    state_qmb = limits.qmb[state]
    qmb = np.round(fpg * max_(p.qmb.fpl_limit, state_qmb), 2)
    # Connecticut General Statutes §17b-256f requires income below 211%.
    strict_qmb = (state == "CT") & (state_qmb > p.qmb.fpl_limit)
    within_qmb = where(strict_qmb, income < qmb, income <= qmb)
    slmb = np.round(fpg * max_(p.slmb.fpl_limit, limits.slmb[state]), 2)
    within_slmb = where(inclusive, income <= slmb, income < slmb)

    # 42 USC 1396a(a)(10)(E)(iv) gives Medicaid priority over QI.
    # Keep the existing federal test during spend-down so that expanding
    # QI cannot remove the premium expense that establishes eligibility.
    if before_medicaid:
        within_qi = income < np.round(fpg * p.qi.fpl_limit, 2)
    else:
        qi = np.round(fpg * max_(p.qi.fpl_limit, limits.qi[state]), 2)
        within_qi = where(inclusive, income <= qi, income < qi)
    return within_qmb, within_slmb, within_qi
