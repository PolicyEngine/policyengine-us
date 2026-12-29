from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    ma_msp_annual_limit,
    msp_annual_amount,
)
from policyengine_us.variables.gov.states.ct.dss.msp._ct_msp import ct_msp_income_test
from policyengine_us.variables.gov.states.me.dhhs.msp._income import me_msp_income_test
from policyengine_us.variables.gov.states.ri.eohhs.msp._income import ri_msp_income_test
from policyengine_us.variables.gov.states.vt.dvha.msp._income import vt_msp_income_test
from policyengine_us.variables.gov.states.wa.hca.msp._wa_msp_income_test import (
    wa_msp_income_test,
)

in_msp_income_test = import_module(
    "policyengine_us.variables.gov.states.in.fssa.msp._in_msp"
).in_msp_income_test


def msp_tier_limits(person, period, parameters, *, before_medicaid=False):
    """Return the three independent MSP upper-limit tests for a month."""
    p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    state = person.household("state_code_str", period)
    limits = p.state_fpl_limit
    inclusive = limits.includes_upper_limit[state]

    income = msp_annual_amount(person("msp_countable_income", period))
    fpg = msp_annual_amount(person("msp_fpg", period))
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
    # These states use different family budgets, guideline dates or
    # rounding. Apply them only to residents of that state, preserving
    # the federal QI test during the preliminary Medicaid calculation.
    results = {"qmb": income <= qmb, "slmb": within_slmb, "qi": within_qi}
    for code, income_test in (
        ("CT", ct_msp_income_test),
        ("IN", in_msp_income_test),
        ("ME", me_msp_income_test),
        ("RI", ri_msp_income_test),
        ("VT", vt_msp_income_test),
        ("WA", wa_msp_income_test),
    ):
        matches = state == code
        if not np.any(matches):
            continue
        for tier, result in results.items():
            if before_medicaid and tier == "qi":
                continue
            results[tier] = where(
                matches, income_test(person, period, parameters, tier, result), result
            )
    return results["qmb"], results["slmb"], results["qi"]
