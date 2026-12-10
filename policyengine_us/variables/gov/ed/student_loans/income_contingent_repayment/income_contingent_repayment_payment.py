from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.student_loans.student_loan_borrower_income_helpers import (
    DEPENDENT_BORROWER_INCOME,
    borrower_discretionary_income,
    income_contingent_repayment_factor,
)
from policyengine_us.variables.gov.ed.student_loans.student_loan_amortization_helpers import (
    amortized_monthly_payment,
)
from policyengine_us.variables.gov.ed.student_loans.student_loan_payment_adjustment_helpers import (
    income_contingent_minimum_payment_adjustment,
)


class income_contingent_repayment_payment(Variable):
    value_type = float
    entity = Person
    label = "Income-Contingent Repayment plan monthly payment"
    documentation = (
        "Monthly payment owed by a borrower under the Income-Contingent "
        "Repayment plan: the lesser of the 12-year fixed payment on the "
        "borrower's balance times the income percentage factor, and the plan "
        "rate times discretionary income, then with the plan's minimum "
        "payment of 685.209(g)(2) on that unrounded amount (greater than $0 "
        "and at most $5 is $5), rounded to the cent. The fixed payment "
        "amortizes the current balance at the "
        "loans' interest rate, not the balance when the borrower entered the "
        "plan. Joint filers use the couple's combined income, and each "
        "spouse's payment uses only their own balance; the payment is not "
        "prorated, because 34 CFR 685.209(g)(1) adjusts only the other plans. "
        "Married borrowers who elect to repay jointly (685.209(f)(4)(ii)) are "
        "not modeled. A borrower whom another taxpayer claims as a dependent "
        "pays on their own income "
        "(income_driven_repayment_dependent_adjusted_gross_income): the "
        "income percentage factor at that income, and discretionary income "
        "above the poverty guideline for their own family size "
        "(income_driven_repayment_dependent_family_size). The factor comes "
        "from the married or head of household table for a married dependent "
        "and the single table otherwise, since a dependent files no joint "
        "return. A dependent is married who lives with their spouse "
        "(dependent_lives_with_spouse) or is separated from them "
        "(is_separated), unless legally separated under a decree of divorce "
        "or separate maintenance (is_separated_under_decree), which IRC "
        "7703(a)(2) treats as not married. A married dependent who lives "
        "apart from their spouse for another reason is not identified and "
        "uses the single table. The claiming taxpayer's income does not "
        "enter. A borrower with a Direct Loan made on or after July 1, 2026 "
        "cannot use the plan and owes nothing under it: "
        "income_driven_repayment_eligible excludes them, and the payment "
        "checks the date itself, so the bar holds when that flag is set as "
        "an input. "
        "The other limits "
        "on who can repay under the plan are not modeled: repaying under the "
        "plan on July 1, 2024, and the plan's end on June 30, 2028 "
        "(685.209(c)(5)). Consolidation loans that repaid Parent PLUS loans "
        "are not included. Of the income-driven plans, only this one can "
        "repay them, except that one being repaid under this plan, PAYE or "
        "IBR at any time from July 4, 2025 through June 30, 2028 is not an "
        "excepted consolidation loan (20 U.S.C. 1098e(a)(2)(B); "
        "685.209(b)(6)(ii))."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "income_driven_repayment_eligible"
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title20-section1087e&num=0&edition=prelim",
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title20-section1098e&num=0&edition=prelim",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(b)(6)(ii)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(c)(5)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(5)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(1)(ii)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(f)(4)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(g)(2)",
        "https://www.govinfo.gov/content/pkg/FR-2026-05-01/pdf/2026-08556.pdf#page=123",
        "https://www.govinfo.gov/content/pkg/FR-2026-06-09/pdf/2026-11540.pdf#page=2",
        "https://www.law.cornell.edu/uscode/text/26/7703#a_2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.student_loans.income_contingent_repayment
        year = period.this_year
        balance = person("federal_student_loan_balance", year)
        annual_rate = person("federal_student_loan_interest_rate", year)
        number_of_payments = p.repayment_period * MONTHS_IN_YEAR
        fixed_payment = amortized_monthly_payment(
            balance, annual_rate, number_of_payments
        )
        # A head or spouse uses the tax unit's factor and discretionary
        # income. A borrower claimed as a tax dependent uses their own income
        # and family size (685.209(b)(9), (b)(10), (e)(1)(ii)). Their factor
        # comes from the single table unless they are married, when the
        # married or head of household table applies. An informal
        # separation leaves them married. IRC 7703(a)(2) treats a person
        # separated under a decree of divorce or separate maintenance as
        # not married.
        is_dependent = person("is_tax_unit_dependent", year)
        lives_with_spouse = person("dependent_lives_with_spouse", year)
        is_separated = person("is_separated", year)
        separated_under_decree = person("is_separated_under_decree", year)
        is_married = (lives_with_spouse | is_separated) & ~separated_under_decree
        dependent_factor = income_contingent_repayment_factor(
            person(DEPENDENT_BORROWER_INCOME, year),
            ~is_married,
            period,
            parameters,
        )
        factor = where(
            is_dependent,
            dependent_factor,
            person.tax_unit(
                "income_contingent_repayment_income_percentage_factor", period
            ),
        )
        discretionary_income = borrower_discretionary_income(
            person,
            period,
            parameters,
            "income_contingent_repayment_discretionary_income",
            p.fpg_exempt_rate,
        )
        income_payment = p.rate * discretionary_income
        calculated_payment = min_(fixed_payment * factor, income_payment)
        adjusted_payment = income_contingent_minimum_payment_adjustment(
            calculated_payment, p.minimum_payment
        )
        # 20 U.S.C. 1087e(d)(6)-(7) and 34 CFR 685.209(c)(5)(i)(C), (d)(5)
        # limit the plan to borrowers with no Direct Loan made on or after
        # July 1, 2026. income_driven_repayment_eligible applies the same
        # date; checking it here keeps the bar when that flag is an input.
        has_new_loan = person(
            "has_federal_student_loan_made_on_or_after_2026_07_01", year
        )
        return where(has_new_loan, 0, min_(adjusted_payment, balance))
