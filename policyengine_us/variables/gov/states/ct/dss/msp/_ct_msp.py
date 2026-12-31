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
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    couple = spouse >= 0
    lag = period.start.month < p.fpg_update_month
    guideline = fpg(1 + couple.astype(int), "CONTIGUOUS_US", period, parameters, lag)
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
    veterans_benefits = person("veterans_benefits", period)
    excluded = min_(
        veterans_benefits,
        person("medicaid_ltss_va_aid_and_attendance_income", period),
    )
    if p.excludes_va_pension:
        # 38 U.S.C. 5304(a)(1) allows one VA award at a time on a person's own
        # service, so a pensioner's VA benefits are all taken to be pension.
        excluded = where(
            person("receives_veterans_pension", year), veterans_benefits, excluded
        )
    unearned = max_(unearned - excluded, 0)
    # UPM P-4530.25 applies the earned disregard to the applying unit. A
    # working spouse who is not on Medicare instead deducts employment
    # expenses under UPM 5020.70(C)(3). The model takes off payroll tax. It
    # does not take off income tax, union dues, tools, lunches or travel.
    applying_spouse = msp_spouse_value(person("is_medicare_eligible", year), spouse)
    spouse_earnings = msp_spouse_value(earned, spouse)
    payroll_tax = msp_spouse_value(
        add(
            person,
            period,
            ["employee_social_security_tax", "employee_medicare_tax"],
        ),
        spouse,
    )
    deemed_earnings = where(applying_spouse, 0, max_(spouse_earnings - payroll_tax, 0))
    earned = earned + where(applying_spouse, spouse_earnings, 0)
    unearned = unearned + msp_spouse_value(unearned, spouse)
    countable = _apply_ssi_exclusions_monthly(
        earned, unearned, parameters, period, general_exclusion=0
    )
    # C.G.S. 17b-256f sets each tier below an exact share of the guideline.
    limit = np.round(guideline * rate / MONTHS_IN_YEAR, 6)
    return countable + deemed_earnings < limit
