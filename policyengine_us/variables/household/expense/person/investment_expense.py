from policyengine_us.model_api import *


class investment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Investment expenses"
    unit = USD
    documentation = (
        "Costs of producing investment income, other than interest, that limit "
        "California's investment interest deduction (Form FTB 3526 line 5), "
        "such as depreciation on property held for investment. Nothing "
        "deducts this input. To deduct investment fees, use "
        "other_limited_miscellaneous_deductions. Line 5 also counts the part "
        "of those fees deducted above the 2% floor, which the model does not "
        "carry over. For a filer with no investment interest, the model adds "
        "this amount to California minimum tax income, and it should not. "
        "D.C. subtracts these expenses on Form 4952 line 5 from the income "
        "that limits deductible investment interest. Investment expenses are "
        "your allowed deductions, other than interest expense, directly "
        "connected with the production of investment income. Include costs "
        "such as depreciation on investment property only if deductible on "
        "your return. For 2018 and later exclude miscellaneous itemized "
        "deductions such as investment fees."
    )
    definition_period = YEAR
    reference = (
        "https://www.ftb.ca.gov/forms/2025/2025-3526.pdf",
        "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=4",
        # Public Law 119-21, section 70110.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
    )
