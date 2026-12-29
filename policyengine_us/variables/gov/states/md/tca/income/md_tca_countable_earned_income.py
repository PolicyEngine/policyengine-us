from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.tca.income.md_tca_gross_earned_income import (
    budget_earnings,
    earnings_in_cents,
)


class md_tca_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca.income.deductions.earned
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        # 20% disregard for applicants, 40% disregard for enrolled recipients
        rate = where(is_enrolled, p.recipient, p.applicant)
        after_disregard = gross_earned * (1 - rate)
        childcare_deduction = spm_unit("md_tca_childcare_deduction", period)
        return max_(after_disregard - childcare_deduction, 0)

    def formula_2022_11(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca.income.deductions.earned
        rate = where(spm_unit("is_tanf_enrolled", period), p.recipient, p.applicant)
        return countable_earnings(spm_unit, period, parameters, rate)


def countable_earnings(spm_unit, period, parameters, wage_rate):
    p = parameters(period).gov.states.md.tca.income
    wages, business = wages_and_business(spm_unit.members, period, parameters)
    after_disregard = spm_unit.sum(wages) * (1 - wage_rate) + spm_unit.sum(business) * (
        1 - p.deductions.earned.self_employment
    )
    return max_(after_disregard - spm_unit("md_tca_childcare_deduction", period), 0)


def members_countable_earnings(spm_unit, period, parameters, earnings, wage_rate):
    """Split the unit's countable earnings among its earners."""
    p = parameters(period).gov.states.md.tca.income
    wages, business = wages_and_business(spm_unit.members, period, parameters)
    after_disregard = wages * (1 - spm_unit.project(wage_rate)) + business * (
        1 - p.deductions.earned.self_employment
    )
    # No input says whose work the care payments allow, so they come off in
    # proportion to earnings after the disregards.
    total = spm_unit.sum(after_disregard)
    left = np.divide(earnings, total, out=np.zeros_like(total), where=total > 0)
    return after_disregard * spm_unit.project(left)


def wages_and_business(person, period, parameters):
    p = parameters(period).gov.states.md.tca.income
    gross = person("md_tca_gross_earned_income", period)
    # Limit the business portion to included earnings. Wages get the remainder.
    _, business_cents = earnings_in_cents(person, period, parameters)
    business = min_(budget_earnings(business_cents, p), max_(gross, 0))
    return gross - business, business
