from policyengine_us.model_api import *


class federal_student_loan_is_consolidated(Variable):
    value_type = bool
    entity = Person
    label = (
        "Federal student loan balance is a Direct Consolidation Loan that "
        "entered repayment on or after July 1, 2006"
    )
    documentation = (
        "The person's federal_student_loan_balance is a Direct Consolidation "
        "Loan that entered repayment from July 1, 2006 through June 30, 2026 "
        "and did not repay parent PLUS loans (a consolidation loan that did "
        "is in federal_parent_plus_loan_balance and flagged by "
        "federal_parent_plus_loan_is_consolidated). Its standard repayment "
        "plan runs 10 to 30 years depending on the total of the consolidation "
        "loan and the borrower's other education loans, which count up to "
        "the amount of the consolidation loan, instead of 10 years. Leave it "
        "false for Direct Loans that were not consolidated and for "
        "consolidation loans that entered repayment before July 1, 2006, "
        "which repay over 10 years. A consolidation loan made on or after "
        "July 1, 2026 is a new Direct Loan "
        "(has_federal_student_loan_made_on_or_after_2026_07_01) and repays "
        "under the tiered standard plan. The flag covers the whole balance, "
        "so a borrower with both a consolidation loan and unconsolidated "
        "Direct Loans is not split. The income-driven repayment cap "
        "(income_driven_repayment_standard_payment) stays on the 10-year "
        "standard plan for flagged borrowers."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ecfr.gov/current/title-34/section-685.208#p-685.208(b)(1)",
        "https://www.ecfr.gov/current/title-34/section-685.208#p-685.208(b)(2)",
        "https://www.ecfr.gov/current/title-34/section-685.220#p-685.220(i)(2)(ii)",
    )
