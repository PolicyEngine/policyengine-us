from policyengine_us.model_api import *


class mo_tanf_earned_income_deductions_person(Variable):
    value_type = float
    entity = Person
    label = "Missouri TANF earned income deductions for one earner"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf#page=36",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-10/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-20/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # 13 CSR 40-2.310(9)(A) and (9)(D) apply the disregards to each
        # participant's earned income separately; DSS Manual
        # 0210.015.30.10: "If more than one person has earned income,
        # apply the $30 plus 1/3 disregard to each person's net income."
        # For a self-employment loss (negative gross), both branches
        # return the negative gross unchanged, so the loss cancels exactly
        # against the same person's gross in mo_tanf_countable_income.
        # Do not floor earnings here without flooring
        # mo_tanf_gross_earned_income in the same change — a one-sided
        # floor breaks the cancellation.
        p = parameters(period).gov.states.mo.dss.tanf.earned_income_disregard
        gross_earned = person("tanf_gross_earned_income", period)
        # The applicant branch uses the initial deduction schedule.
        # Not an active TA participant when employment began (DSS Manual
        # 0210.015.30.10): deduct the standard work exemption first, then
        # $30, then one-third of the remainder.
        work_expense = min_(gross_earned, p.amount)
        after_work_expense = max_(gross_earned - p.amount, 0)
        thirty = min_(after_work_expense, p.thirty_plus_one_third.flat_amount)
        one_third = (after_work_expense - thirty) * p.thirty_plus_one_third.percentage
        new_applicant = work_expense + thirty + one_third
        # Active TA participant when employment began (DSS Manual
        # 0210.015.30.20; 13 CSR 40-2.310(9)(D)): apply the two-thirds
        # disregard to gross earnings first, then the work exemption.
        two_thirds = gross_earned * p.two_thirds_disregard.percentage
        work_expense_after_two_thirds = min_(gross_earned - two_thirds, p.amount)
        two_thirds_deductions = two_thirds + work_expense_after_two_thirds
        # The work exemption remains after exhaustion, including on
        # reapplication (DSS Manual 0210.015.30.10 and 0210.015.30.20).
        months_used = person("mo_tanf_two_thirds_disregard_months_used", period)
        limit_reached = months_used >= p.two_thirds_disregard.max_months
        qualifies = person("mo_tanf_qualifies_for_two_thirds_disregard", period)
        deductions = where(qualifies, two_thirds_deductions, new_applicant)
        return where(limit_reached, work_expense, deductions)
