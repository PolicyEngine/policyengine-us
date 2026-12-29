from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_social_security_adjustment,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


def ct_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period).gov.states.ct.dss.msp
    limits = parameters(
        period
    ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
    rate = limits[tier].CT
    if not rate:
        return federal_result
    spouse = _ssi_spouse_index(person, period.this_year)
    couple = spouse >= 0
    lag = period.start.month < p.fpg_update_month
    guideline = fpg(1 + couple.astype(int), "CONTIGUOUS_US", period, parameters, lag)
    rounding = p.limit_rounding[0]
    if rounding == "NONE":
        # C.G.S. 17b-256f sets each tier below an exact share of the guideline.
        limit = np.round(guideline * rate / MONTHS_IN_YEAR, 6)
    else:
        # Earlier UPM tables apply the share to a whole-dollar monthly guideline.
        monthly = guideline / MONTHS_IN_YEAR
        base = np.ceil(monthly) if rounding == "CEIL_BASE" else np.floor(monthly + 0.5)
        limit = np.round(base * rate, 2)
    # DSS budgets gross monthly dollars and cents. Converting the model's
    # annual float32 flows can otherwise put an exact pension a fraction of a
    # cent away from a limit. Round before the earned-income disregard.
    # UPM 2540.94 D.4.a disregards the January Social Security increase until
    # the Department adopts the new guideline.
    earned = np.round(person("ssi_earned_income", period).astype(float), 2)
    unearned = np.round(
        person("ssi_unearned_income", period).astype(float)
        + msp_social_security_adjustment(person, period, parameters, lag),
        2,
    )
    if p.excluded_va_pensions:
        unearned = max_(
            unearned
            - min_(
                person("veterans_benefits", period),
                add(person, period, p.excluded_va_pensions),
            ),
            0,
        )
    # UPM P-4530.25 applies the earned disregard to the applying unit.
    # A working spouse outside the unit can deduct allowable employment
    # expenses under UPM 5020.70(C)(3) from the earnings deemed to the unit.
    applying_spouse = msp_spouse_value(person("ct_msp_is_applicant", period), spouse)
    spouse_earnings = msp_spouse_value(earned, spouse)
    expenses = msp_spouse_value(
        person("ct_msp_nonapplicant_employment_expenses", period), spouse
    )
    deemed_earnings = where(applying_spouse, 0, max_(spouse_earnings - expenses, 0))
    earned = earned + where(applying_spouse, spouse_earnings, 0)
    unearned = unearned + msp_spouse_value(unearned, spouse)
    countable = _apply_ssi_exclusions_monthly(
        earned, unearned, parameters, period, general_exclusion=0
    )
    countable = countable + deemed_earnings
    if p.connpace_limit.single:
        # The original expansion disregarded unearned income. Earnings alone
        # cannot make use of the disregard, and QI cannot exceed ConnPACE.
        federal = parameters(
            period
        ).gov.hhs.medicare.savings_programs.eligibility.income
        if tier == "qi":
            limit = min_(
                limit, where(couple, p.connpace_limit.couple, p.connpace_limit.single)
            )
        return (countable <= limit) & (
            (countable - unearned) <= base * federal[tier].fpl_limit
        )
    # The UPM tables from March 2013 and C.G.S. 17b-256f from January 2014
    # assign income at a tier's limit to the next tier.
    if rounding == "CEIL_BASE":
        return countable <= limit
    return countable < limit
