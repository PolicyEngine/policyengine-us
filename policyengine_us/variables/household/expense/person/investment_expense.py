from policyengine_us.model_api import *


class investment_expenses(Variable):
    value_type = float
    entity = Person
    label = "Investment expenses"
    unit = USD
    documentation = (
        "Costs of producing investment income, other than interest, that limit "
        "California's investment interest deduction (Form FTB 3526 line 5), "
        "such as depreciation on property held for investment. Only "
        "California's investment interest formulas read this input, and "
        "nothing deducts it. To deduct investment fees, use "
        "other_limited_miscellaneous_deductions. Entering the same fee in both "
        "counts it twice in California: as a miscellaneous deduction and "
        "against investment interest."
    )
    definition_period = YEAR
    reference = "https://www.ftb.ca.gov/forms/2025/2025-3526.pdf"
