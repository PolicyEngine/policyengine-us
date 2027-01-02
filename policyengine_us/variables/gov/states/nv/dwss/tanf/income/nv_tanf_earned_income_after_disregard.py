from policyengine_us.model_api import *


class nv_tanf_earned_income_after_disregard(Variable):
    value_type = float
    entity = Person
    label = "Nevada TANF earned income after work expense disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dss.nv.gov/uploadedFiles/dwssnvgov/content/TANF/TANF_State_Plan_FINAL%20_Effective_12.31.20.pdf#page=17",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=22",
    )
    documentation = (
        "Under A-650.4, from the August 2025 edition, a nonqualifying parent "
        "identified by a child's parent ID, an unambiguous own-child count "
        "or a support determination receives no work expense deduction. "
        "Student exclusions still apply."
    )
    defined_for = StateCode.NV

    def formula(person, period, parameters):
        earnings = person("nv_tanf_gross_earned_income", period)
        payment_exempt = person("nv_tanf_student_earnings_exempt_for_payment", period)
        # This is the standard work-expense track. The staged wage-earner
        # disregard depends on each wage earner's prior use of the disregard.
        payment_earnings = where(payment_exempt, 0, earnings)
        parent = person("nv_tanf_is_obligated_parent", period)
        qualified = person("nv_tanf_meets_immigration_requirement", period)
        return where(
            parent & ~qualified,
            payment_earnings,
            nv_tanf_net_of_work_expense(payment_earnings, period, parameters),
        )


def nv_tanf_net_of_work_expense(earnings, period, parameters):
    p = parameters(period).gov.states.nv.dwss.tanf.income.work_expense_disregard
    return max_(earnings - max_(p.flat_amount, earnings * p.rate), 0)
