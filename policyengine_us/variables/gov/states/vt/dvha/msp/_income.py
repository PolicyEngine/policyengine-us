from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_annual_amount,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_family_income import (
    msp_family_income,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def vt_msp_countable_income(person, period, parameters, spouse):
    support = person("child_support_expense", period)
    return msp_family_income(
        person,
        period,
        parameters,
        spouse,
        person("ssi_ineligible_child_allocation_monthly", period),
        court_ordered_support=support + msp_spouse_value(support, spouse),
    )


def vt_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period).gov.states.vt.dvha.msp
    limits = parameters(
        period
    ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
    rate = limits[tier].VT
    if not rate:
        return federal_result
    if p.includes_dependent_relatives:
        size = person("part_d_lis_family_size", period.this_year)
    else:
        size = 1 + (_ssi_spouse_index(person, period.this_year) >= 0)
    guideline = fpg(size, "CONTIGUOUS_US", period, parameters)
    if p.forecast_fpg.first_person:
        forecast = (
            p.forecast_fpg.first_person + (size - 1) * p.forecast_fpg.additional_person
        )
        if period.start.month < p.fpg_update_month:
            guideline = forecast
        else:
            guideline = max_(forecast, guideline)
    income = person("msp_countable_income", period)
    annual_limit = np.round(guideline * rate, 2)
    # QMB, and SLMB once it is subsumed into QMB, include the rounded-up
    # ceiling. HBEE 8.07(b)(3) requires QI income less than the percentage.
    subsumed = limits.qmb.VT == limits.slmb.VT
    if tier == "qi" or (tier == "slmb" and not subsumed):
        return msp_annual_amount(income) < annual_limit
    return income <= np.ceil(annual_limit / MONTHS_IN_YEAR)
