from policyengine_us.model_api import *


class investment_fees(Variable):
    value_type = float
    entity = Person
    label = "Investment fees included in other limited miscellaneous deductions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The investment portion of other_limited_miscellaneous_deductions "
        "before the 2% floor. Include these fees in that total as well. "
        "Form 4952 counts only the fees allowed after the floor. Report "
        "already deductible costs such as depreciation in investment_expenses."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/f4952--2017.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2017.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=21",
    )
