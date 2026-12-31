from policyengine_us.model_api import *
from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_family_income import (
    msp_family_income,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
    msp_unearned_income,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
    _ssi_spouse_index,
)


def me_msp_child_allocation_eligible(person, period, parameters):
    # MaineCare Part 7 § 2.2.1(I)(B)(4)-(5) uses regular attendance.
    year = period.this_year
    age = person("monthly_age", period)
    child_limit = parameters(period).gov.states.me.dhhs.msp.child_age_limit
    student_limit = parameters(
        period
    ).gov.ssa.ssi.eligibility.child.deeming_student_age_limit
    regular = person("medicaid_ltss_is_ssi_regularly_attending_student", period)
    reported = person(
        "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", period
    )
    attending = regular | (person("is_full_time_student", year) & ~reported)
    age_eligible = (age < child_limit) | (attending & (age < student_limit))
    if not np.any(age_eligible):
        return age_eligible
    # § 2.2.2(III) excludes these cash benefits. SNAP alone does not bar
    # the allocation. TANF enrollment is reported for the SPM unit.
    return (
        age_eligible
        & ~_ssi_is_married(person, year)
        & ~person("is_household_head", year)
        & ~person.spm_unit("is_tanf_enrolled", period)
        & ~receives_ssi_for_period(
            person, period, branch_name=person.simulation.branch_name
        )
        & (person("ssi", period) == 0)
        & (person("me_ssp", period) == 0)
    )


def me_msp_countable_income(person, period, parameters, spouse):
    # Not modeled: MaineCare Part 7 § 2.2.3 counts a parent's income for a child
    # on Medicare. In the model, only kidney failure gives a child Medicare.
    p = parameters(period).gov.states.me.dhhs.msp
    allowance = parameters(period).gov.ssa.ssi.amount.individual * p.allocation_rate
    child_income = max_(person("ssi_earned_income", period), 0) + max_(
        msp_unearned_income(person, period, parameters) / MONTHS_IN_YEAR, 0
    )
    child = me_msp_child_allocation_eligible(person, period, parameters) & ~person(
        "is_ssi_eligible_individual", period.this_year
    )
    child_allocation = where(child, max_(allowance - child_income, 0), 0)
    spouse_is_ineligible = (spouse >= 0) & ~msp_spouse_value(
        person("is_medicare_eligible", period.this_year), spouse
    )
    support = msp_spouse_value(person("child_support_expense", period), spouse)
    income = msp_family_income(
        person,
        period,
        parameters,
        spouse,
        child_allocation,
        where(spouse_is_ineligible, allowance + support, 0),
    )
    disregard = where(
        spouse >= 0, p.income_disregard.couple, p.income_disregard.individual
    )
    return max_(income - disregard, 0)


def me_msp_income_test(person, period, parameters, tier, federal_result):
    limits = parameters(
        period
    ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
    rate = limits[tier].ME
    if not rate:
        return federal_result
    spouse = _ssi_spouse_index(person, period.this_year)
    guideline = fpg(1 + (spouse >= 0), "CONTIGUOUS_US", period, parameters)
    return person("msp_countable_income", period) <= np.ceil(
        guideline * rate / MONTHS_IN_YEAR
    )
