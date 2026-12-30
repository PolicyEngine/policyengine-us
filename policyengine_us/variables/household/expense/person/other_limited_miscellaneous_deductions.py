from policyengine_us.model_api import *


class other_limited_miscellaneous_deductions(Variable):
    value_type = float
    entity = Person
    label = "Investment fees and other costs of producing income, before the 2% floor"
    unit = USD
    documentation = (
        "Costs of producing or collecting income, or of managing property held "
        "to produce income, that a filer deducts under 26 U.S.C. 212(1) or (2) "
        "on the federal miscellaneous lines (2017 Schedule A line 23). Examples "
        "are investment advice fees, custodial fees and safe deposit box rent. "
        "Enter the cost before the 2% floor. Only the head's and spouse's "
        "amounts count. Leaves out employee expenses "
        "(unreimbursed_business_employee_expenses), tax preparation fees "
        "(tax_preparation_fees), repayments of income held under a claim of "
        "right (claim_of_right_repayment), casualty, theft and bank deposit "
        "losses, card fees for paying tax, and investment interest. Also "
        "leaves out three costs that Arkansas does not allow, so that one "
        "amount fits every state: fees to collect interest and dividends, "
        "service charges on dividend reinvestment plans, and expenses passed "
        "through from an entity. Federal law to 2017 and some other states "
        "allow some of these, so the deduction can be too small there. To "
        "deduct a fee, use this input and not investment_expenses, which "
        "limits California's investment interest deduction and enters its "
        "minimum tax. California's Form FTB 3526 line 5 also counts the part "
        "of these fees deducted above the 2% floor. The model does not carry "
        "that part over."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/67#b",
        "https://www.law.cornell.edu/uscode/text/26/212",
        # 2017 Schedule A instructions, line 23
        "https://www.irs.gov/pub/irs-prior/i1040sca--2017.pdf#page=12",
        # 2025 Arkansas instructions, Form AR3 line 21: "Items not deductible"
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=21",
    )
