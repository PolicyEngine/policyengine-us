from policyengine_us.model_api import *


class income_driven_repayment_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the Income-Based Repayment, Pay As You Earn and Income-Contingent Repayment plans"
    documentation = (
        "The person has loans that the Income-Based Repayment, Pay As You "
        "Earn and Income-Contingent Repayment plans can repay and has not "
        "received a Direct Loan made on or after July 1, 2026 "
        "(has_federal_student_loan_made_on_or_after_2026_07_01). Such a "
        "borrower can repay only under the Repayment Assistance Plan or the "
        "tiered standard plan: 34 CFR 685.209(c)(4)(v) and (c)(5)(i)(C) close "
        "the Pay As You Earn and Income-Contingent Repayment plans to them, "
        "and 685.209(d)(5) limits all three plans to Direct Loans made before "
        "that date. The Income-Based Repayment, Pay As You Earn and "
        "Income-Contingent Repayment payments also check the date "
        "themselves, so setting this flag as an input does not open those "
        "plans to such a borrower. The SAVE counterfactual "
        "(save_plan_payment) does not use "
        "this flag, so it is computed even for a borrower whom 685.209(c)(2) "
        "bars from that plan. A borrower whom another taxpayer claims as a "
        "dependent is eligible like any other, since 685.209(c)(3)-(5) do not "
        "exclude them. Their payment comes from their own income "
        "(income_driven_repayment_dependent_adjusted_gross_income) and family "
        "size (income_driven_repayment_dependent_family_size), not from the "
        "claiming taxpayer's return. The plans' other conditions are not "
        "modeled here, such as being a new borrower or repaying under the "
        "plan on July 1, 2024 for Pay As You Earn."
    )
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title20-section1087e&num=0&edition=prelim",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(c)(3)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(c)(4)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(c)(5)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(1)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(2)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(3)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(d)(5)",
    )

    def formula(person, period, parameters):
        has_eligible_loans = (
            person("federal_student_loan_balance", period.this_year) > 0
        )
        # 20 U.S.C. 1087e(d)(1), (d)(6) and (d)(7) and 34 CFR
        # 685.209(c)(4)(v), (c)(5)(i)(C) and (d)(5): a borrower with a Direct
        # Loan made on or after July 1, 2026 repays only under the Repayment
        # Assistance Plan or the tiered standard plan.
        has_new_loan = person(
            "has_federal_student_loan_made_on_or_after_2026_07_01", period.this_year
        )
        return has_eligible_loans & ~has_new_loan
