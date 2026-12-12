from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_family_income import (
    msp_total_for_children,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_countable_amounts,
    msp_spouse_value,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ri_msp_deemed_income(person, period, parameters, spouse, own_income):
    # § 1.11.5(C) allows an ineligible child's living allowance and child
    # support paid for a child outside the home before testing the spouse's
    # *net* income against the difference in the SSI benefit rates.
    year = period.this_year
    earned = max_(
        person("ssi_earned_income", period)
        - person("ssi_blind_or_disabled_working_student_exclusion", period),
        0,
    )
    unearned = max_(person("ssi_unearned_income", period), 0)
    spouse_earned = msp_spouse_value(earned, spouse)
    spouse_unearned = msp_spouse_value(unearned, spouse)
    dependent = person("age", year) < 19
    allocations = msp_total_for_children(
        person,
        period,
        spouse,
        dependent * person("ssi_ineligible_child_allocation_monthly", period),
    )
    support = msp_spouse_value(person("child_support_expense", period), spouse)
    deductions = allocations + support
    spouse_earned = max_(spouse_earned - max_(deductions - spouse_unearned, 0), 0)
    spouse_unearned = max_(spouse_unearned - deductions, 0)
    net_spouse = _apply_ssi_exclusions_monthly(
        spouse_earned, spouse_unearned, parameters, period
    )
    combined = _apply_ssi_exclusions_monthly(
        earned + spouse_earned, unearned + spouse_unearned, parameters, period
    )
    ssi = parameters(period).gov.ssa.ssi.amount
    return where(net_spouse > ssi.couple - ssi.individual, combined, own_income)


def ri_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period).gov.states.ri.eohhs.msp.income_limit
    rate = p[tier]
    if not rate:
        return federal_result
    income = person("msp_countable_income", period)
    spouse = _ssi_spouse_index(person, period.this_year)
    # A community applicant has an individual budget from the month a
    # spouse becomes eligible for ongoing Medicaid LTSS, even at home.
    ltss_spouse = msp_spouse_value(
        person("ri_msp_receives_ongoing_medicaid_ltss", period), spouse
    )
    spouse = where(ltss_spouse, -1, spouse)
    joint = msp_spouse_value(person("ri_msp_is_applicant", period), spouse)
    nonapplying_spouse = (spouse >= 0) & ~joint
    undeemed_income = income
    personal_budget = ltss_spouse | nonapplying_spouse
    if np.any(personal_budget) and not has_input_for_period(
        person.simulation, "msp_countable_income", period
    ):
        personal, _, _ = msp_countable_amounts(person, period, parameters, spouse)
        undeemed_income = where(personal_budget, personal / MONTHS_IN_YEAR, income)
        income = where(ltss_spouse, undeemed_income, income)
        if tier == "qi":
            deemed = ri_msp_deemed_income(
                person, period, parameters, spouse, undeemed_income
            )
            income = where(nonapplying_spouse, deemed, income)
    # QMB and SLMB count a joint applicant couple, but do not deem a
    # nonapplying spouse's income. QI also counts deemed income.
    # The eligibility group includes a nonseparated spouse and dependent children under
    # 19 who are not receiving SSI, even when none of their income is deemed
    # (210-RICR-40-05-1 §§ 1.11.2(A)(2) and 1.11.5(A)).
    child = (person("age", period.this_year) < 19) & (person("ssi", period) == 0)
    size = 1 + (spouse >= 0) + msp_total_for_children(person, period, spouse, child)
    guideline = fpg(size, "CONTIGUOUS_US", period, parameters) / MONTHS_IN_YEAR
    slmb_subsumed = p.slmb == p.qmb
    if tier == "qi":
        if not slmb_subsumed:
            return (undeemed_income < guideline * p.slmb) | (income < guideline * rate)
        return (undeemed_income <= np.ceil(guideline * p.slmb)) | (
            income <= np.ceil(guideline * rate)
        )
    if tier == "slmb" and not slmb_subsumed:
        return undeemed_income < guideline * rate
    return undeemed_income <= np.ceil(guideline * rate)
