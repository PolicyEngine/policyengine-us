from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.student_loans.student_loan_borrower_income_helpers import (
    borrower_discretionary_income,
)
from policyengine_us.variables.gov.ed.student_loans.student_loan_payment_adjustment_helpers import (
    small_payment_adjustment,
)


class save_plan_payment(Variable):
    value_type = float
    entity = Person
    label = "SAVE plan monthly payment (counterfactual)"
    documentation = (
        "Monthly payment a borrower would owe under the Saving on a Valuable "
        "Education (SAVE) plan as codified in 34 CFR 685.209(f)(1): the "
        "undergraduate and graduate rates weighted by the borrower's original "
        "balance, times discretionary income, prorated to the borrower's "
        "Direct Loans by income_driven_repayment_balance_share (which counts "
        "a joint filer's spouse's loans and both spouses' FFEL loans), then "
        "with the small payment adjustment of 685.209(g)(1)(iii) on that "
        "unrounded amount, rounded to the cent. A borrower whom another "
        "taxpayer claims as a dependent pays on their own income "
        "(income_driven_repayment_dependent_adjusted_gross_income) above the "
        "plan's multiple of the poverty guideline for their own family size "
        "(income_driven_repayment_dependent_family_size), with no spousal "
        "proration; the claiming taxpayer's income and loans do not enter. It "
        "assumes the borrower is "
        "enrolled in the plan and in active repayment, not in deferment, "
        "forbearance or default. Courts have blocked the SAVE plan, so this is a "
        "counterfactual: it is computed for periods with plan parameters and does not mean the "
        "plan is available. It is also computed for a borrower with a Direct "
        "Loan made on or after July 1, 2026, whom 685.209(c)(2) bars from the "
        "plan, so it does not use income_driven_repayment_eligible. The "
        "pre-2023 REPAYE rule that counted a "
        "separately filing spouse's income is not modeled."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(c)(2)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(2)(i)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(f)(1)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(g)(1)",
        "https://www.govinfo.gov/content/pkg/FR-2023-07-10/pdf/2023-13112.pdf#page=82",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.student_loans
        balance = person("federal_student_loan_balance", period.this_year)
        if not np.any(balance > 0):
            return person.filled_array(0)
        # The counterfactual includes REPAYE wherever the model supplies
        # its poverty exemption, independent of the legacy loan cutoff.
        if "fpg_exempt_rate" not in p.save_plan:
            return person.filled_array(0)
        graduate_share = person("federal_student_loan_graduate_share", period.this_year)
        rates = p.save_plan.rate
        rate = (
            rates.undergraduate * (1 - graduate_share) + rates.graduate * graduate_share
        )
        # A head or spouse uses the tax unit's discretionary income. A
        # borrower claimed as a tax dependent uses their own income and
        # family size (685.209(b)(9), (b)(10), (e)(1)).
        discretionary_income = borrower_discretionary_income(
            person,
            period,
            parameters,
            "save_plan_discretionary_income",
            p.save_plan.fpg_exempt_rate,
        )
        balance_share = person(
            "income_driven_repayment_balance_share", period.this_year
        )
        prorated_payment = rate * discretionary_income * balance_share
        adjusted_payment = small_payment_adjustment(
            prorated_payment, p.income_driven_repayment.small_payment
        )
        return min_(adjusted_payment, balance)
