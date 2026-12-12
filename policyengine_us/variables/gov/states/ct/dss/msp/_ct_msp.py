from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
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
    rate = p.income_limit[tier]
    if not rate:
        return federal_result
    spouse = _ssi_spouse_index(person, period.this_year)
    couple = spouse >= 0
    lag = period.start.month < p.fpg_update_month
    guideline = fpg(1 + couple.astype(int), "CONTIGUOUS_US", period, parameters, lag)
    monthly = guideline / MONTHS_IN_YEAR
    if p.limit_rounding[0] == "CEIL_LIMIT":
        limit = np.ceil(np.round(monthly * rate, 6))
    else:
        base = (
            np.ceil(monthly)
            if p.limit_rounding[0] == "CEIL_BASE"
            else np.floor(monthly + 0.5)
        )
        limit = np.round(base * rate, 2)
    # DSS budgets gross monthly dollars and cents. Converting the model's
    # annual float32 flows can otherwise put an exact pension a fraction of a
    # cent above a published limit. Round before the earned-income disregard.
    earned = np.round(person("ssi_earned_income", period).astype(float), 2)
    unearned = np.round(person("ssi_unearned_income", period).astype(float), 2)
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
    on_medicare = person("is_medicare_eligible", period.this_year)
    applying_spouse = msp_spouse_value(on_medicare, spouse)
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
    # The 2013 and following UPM tables assign the exact cap to the next
    # band. Subsequent DSS whole-dollar tables expressly include the cap.
    if p.limit_rounding[0] == "NEAREST_BASE":
        return countable < limit
    return countable <= limit
