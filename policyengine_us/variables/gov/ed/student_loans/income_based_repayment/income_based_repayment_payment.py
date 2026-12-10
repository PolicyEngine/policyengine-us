from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.student_loans.student_loan_borrower_income_helpers import (
    borrower_discretionary_income,
)
from policyengine_us.variables.gov.ed.student_loans.student_loan_payment_adjustment_helpers import (
    small_payment_adjustment,
)


class income_based_repayment_payment(Variable):
    value_type = float
    entity = Person
    label = "Income-Based Repayment plan monthly payment"
    documentation = (
        "Monthly payment owed by a borrower under the Income-Based Repayment "
        "plan, assuming the borrower is enrolled in the plan and in active "
        "repayment, not in deferment, forbearance or default. The payment is "
        "the lesser of the borrower's plan rate times discretionary income "
        "and the borrower's own 10-year standard payment "
        "(income_driven_repayment_standard_payment, on their own Direct and "
        "FFEL loans), under 34 CFR 685.209(f)(2) and (f)(3). That lesser "
        "amount is then prorated to the borrower's Direct Loans under "
        "685.209(g)(1) (income_driven_repayment_balance_share, which for "
        "joint filers divides by both spouses' Direct and FFEL loans). The "
        "small payment adjustment of 685.209(g)(1)(iii) applies to that "
        "unrounded amount: less than $5 is $0, and from $5 up to $10 is $10. "
        "The result is rounded to the cent and capped at the borrower's "
        "Direct Loan balance. Spouses keep their "
        "own rates, so a new borrower pays 10 percent and the other spouse 15 "
        "percent of the same discretionary income, and each spouse's "
        "standard payment covers only their own loans. Because the proration "
        "applies after the cap, a joint filer whose income-based amount "
        "exceeds their standard payment pays that standard payment times "
        "their balance share. The cap uses the current balance, not the "
        "balance when the borrower entered the plan. A borrower whom another "
        "taxpayer claims as a dependent pays on their own income "
        "(income_driven_repayment_dependent_adjusted_gross_income) above the "
        "plan's multiple of the poverty guideline for their own family size "
        "(income_driven_repayment_dependent_family_size), with no spousal "
        "proration; the claiming taxpayer's income and loans do not enter. A "
        "borrower with a Direct Loan made on or after July 1, 2026 cannot use "
        "the plan and owes nothing under it: income_driven_repayment_eligible "
        "excludes them, and the payment checks the date itself, so the bar "
        "holds when that flag is set as an input."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "income_driven_repayment_eligible"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1098e#b_6_A",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(2)(i)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(f)(2)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(f)(3)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(g)(1)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(5)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.student_loans
        new_borrower = person(
            "is_income_based_repayment_new_borrower", period.this_year
        )
        rate = where(
            new_borrower,
            p.income_based_repayment.new_borrower_rate,
            p.income_based_repayment.rate,
        )
        # A head or spouse uses the tax unit's discretionary income. A
        # borrower claimed as a tax dependent uses their own income and
        # family size (685.209(b)(9), (b)(10), (e)(1)).
        discretionary_income = borrower_discretionary_income(
            person,
            period,
            parameters,
            "income_based_repayment_discretionary_income",
            p.income_based_repayment.fpg_exempt_rate,
        )
        # 20 U.S.C. 1098e(b)(6)(A) and 685.209(f)(2)(ii), (f)(3)(ii) make the
        # payment the lesser of the income-based amount and the borrower's own
        # 10-year standard payment on their eligible loans. 685.209(g)(1)
        # adjusts the payment amounts calculated under (f)(1) through (3):
        # (g)(1)(i)(B) and (g)(1)(ii) multiply that lesser amount by the
        # balance shares, so the proration follows the cap.
        balance_share = person(
            "income_driven_repayment_balance_share", period.this_year
        )
        balance = person("federal_student_loan_balance", period.this_year)
        standard_payment = person("income_driven_repayment_standard_payment", period)
        prorated_payment = (
            min_(rate * discretionary_income, standard_payment) * balance_share
        )
        adjusted_payment = small_payment_adjustment(
            prorated_payment, p.income_driven_repayment.small_payment
        )
        # 20 U.S.C. 1087e(d)(1) and (d)(7)(A) and 34 CFR 685.209(d)(5) limit
        # the plan to borrowers with no Direct Loan made on or after July 1,
        # 2026. income_driven_repayment_eligible applies the same date;
        # checking it here keeps the bar when that flag is an input.
        has_new_loan = person(
            "has_federal_student_loan_made_on_or_after_2026_07_01", period.this_year
        )
        return where(has_new_loan, 0, min_(adjusted_payment, balance))
