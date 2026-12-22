from policyengine_us.model_api import *


class other_limited_miscellaneous_deductions(Variable):
    value_type = float
    entity = Person
    label = "Other miscellaneous deductions subject to the 2% floor"
    unit = USD
    documentation = (
        "Miscellaneous itemized deductions under 26 U.S.C. 67(b), before the "
        "2% floor, other than unreimbursed employee expenses and tax "
        "preparation fees, which have their own inputs. Most are section 212 "
        "expenses of producing income or managing investments, such as "
        "investment and custodial fees, safe deposit box rent, and certain "
        "legal and accounting fees (2017 Schedule A line 23). Leaves out "
        "investment interest, repayments of income held under a claim of "
        "right (claim_of_right_repayment), and deductions without the floor, "
        "such as gambling losses. Not modeled: line 23 also held repayments "
        "of $3,000 or less, which the model does not deduct for federal tax "
        "before 2018 or in California and New York. The investment_expenses "
        "input only limits California's investment interest deduction, so "
        "enter those expenses here too."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/67#b",
        "https://www.law.cornell.edu/uscode/text/26/212",
        # 2017 Schedule A instructions, line 23
        "https://www.irs.gov/pub/irs-prior/i1040sca--2017.pdf#page=12",
    )
