from policyengine_us.model_api import *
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


def me_msp_countable_income(person, period, parameters, spouse):
    p = parameters(period).gov.states.me.dhhs.msp
    allowance = parameters(period).gov.ssa.ssi.amount.individual * p.allocation_rate
    child_income = max_(person("ssi_earned_income", period), 0) + max_(
        person("ssi_unearned_income", period), 0
    )
    child = person("is_ssi_ineligible_child", period) & ~person(
        "ssi_receives_public_income_maintenance", period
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
        deemed_unearned=person("me_msp_parental_deemed_income", period),
    )
    disregard = where(
        spouse >= 0, p.income_disregard.couple, p.income_disregard.individual
    )
    return max_(income - disregard, 0)


def me_msp_income_test(person, period, parameters, tier, federal_result):
    rate = parameters(period).gov.states.me.dhhs.msp.income_limit[tier]
    if not rate:
        return federal_result
    spouse = _ssi_spouse_index(person, period.this_year)
    guideline = fpg(1 + (spouse >= 0), "CONTIGUOUS_US", period, parameters)
    return person("msp_countable_income", period) <= np.ceil(
        guideline * rate / MONTHS_IN_YEAR
    )
