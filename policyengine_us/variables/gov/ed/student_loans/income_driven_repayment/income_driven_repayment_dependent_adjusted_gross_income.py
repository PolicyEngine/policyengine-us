from policyengine_us.model_api import *


class income_driven_repayment_dependent_adjusted_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Income-driven repayment adjusted gross income of a tax dependent"
    unit = USD
    documentation = (
        "Own income of a borrower whom another taxpayer claims as a dependent. "
        "It sets that borrower's payment under the Repayment Assistance Plan "
        "and the Income-Based Repayment, SAVE, Pay As You Earn and "
        "Income-Contingent Repayment plans. The law counts the borrower's "
        "income, and a spouse's on a joint return, not the income of the "
        "taxpayer who claims the borrower: 20 U.S.C. 1087e(q)(4)(A) for the "
        "Repayment Assistance Plan, and 34 CFR 685.209(b)(10) and (e)(1) for "
        "all five plans. Under 685.209(b)(10), income is the borrower's "
        "adjusted gross income as reported to the IRS or, without that, an "
        "amount based on alternative documentation of all forms of taxable "
        "income. The model does not compute a dependent's own return, so "
        "this approximates the adjusted gross income on it: "
        "dependent_adjusted_gross_income, which nets business, farm and "
        "rental losses up to the IRC 461(l) limit and capital losses up to "
        "the IRC 1211(b) limit, subtracts the above-the-line deductions the "
        "model attributes to one person, adds taxable Social Security and "
        "leaves out the unemployment compensation excluded in 2020 (IRC "
        "85(c)), plus the dependent's taxable dependent care benefits (IRC "
        "129, Form 1040 line 1e; taxable_dependent_care_benefits), which "
        "dependent_adjusted_gross_income leaves out. Those benefits use the "
        "claiming tax unit's IRC 129 exclusion, split by each member's "
        "benefits, rather than one figured on the dependent's own return. "
        "Deductions the model records only for the tax unit, such as health "
        "savings account contributions, are not subtracted. An explicit "
        "input overrides it, such as the adjusted gross income on the "
        "dependent's own most recent return. It is zero for the head and "
        "spouse of a tax unit, whose payments use "
        "income_driven_repayment_adjusted_gross_income instead."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087e#q_4_A",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(b)(10)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(1)(i)",
        "https://www.ecfr.gov/current/title-34/section-685.209#p-685.209(e)(1)(ii)",
        "https://www.law.cornell.edu/uscode/text/26/62#a",
        "https://www.law.cornell.edu/uscode/text/26/85#c",
        "https://www.law.cornell.edu/uscode/text/26/129#a",
    )
    # dependent_adjusted_gross_income leaves taxable dependent care benefits
    # out to break a cycle through filing status; nothing here feeds filing
    # status, so they are added back.
    adds = ["dependent_adjusted_gross_income", "taxable_dependent_care_benefits"]
