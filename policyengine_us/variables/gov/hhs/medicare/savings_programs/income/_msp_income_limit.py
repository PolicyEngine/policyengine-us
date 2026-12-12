from importlib import import_module

from policyengine_us.model_api import *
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
    inclusive = (tier == "qmb") | (disregard > 0) | ny_expanded
    result = where(inclusive, income <= limit, income < limit)
    # DC grants QMB throughout the expanded band. All cumulative comparisons
    # use that ceiling, including the one used for Part B premium coverage.
    dc_rate = parameters(period).gov.states.dc.dhcf.msp.qmb_income_limit
    result = where(
        (state == StateCode.DC) & (dc_rate > 0), income <= fpg * dc_rate, result
    )
    for code, income_test in (
        (StateCode.CT, ct_msp_income_test),
        (StateCode.IN, in_msp_income_test),
        (StateCode.ME, me_msp_income_test),
        (StateCode.RI, ri_msp_income_test),
        (StateCode.VT, vt_msp_income_test),
        (StateCode.WA, wa_msp_income_test),
    ):
        matches = state == code
        if np.any(matches):
            result = where(
                matches, income_test(person, period, parameters, tier, result), result
            )
    return result
