from policyengine_us.model_api import *


class expenses_deducted_from_business_and_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Expenses deducted from business and rental income"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Enter expenses already subtracted from self-employment, farm, rental, "
        "partnership and S corporation income, excluding cost of goods sold. "
        "Include expenses even for activities with a loss. For a partnership "
        "or S corporation, enter only this person's share. Also include jury "
        "pay turned over to an employer and omitted from miscellaneous_income. "
        "It is gross income deducted in figuring AGI (IRC 62(a)(13)). "
        "The gross income tests for a dependent use this amount: "
        "IRC 152(d)(1)(B) and, through 2023, Montana's dependent exemption. "
        "For a filer or spouse it only counts toward the share of the "
        "standard deduction allowed beside puerto_rico_income or "
        "specified_possession_income. Leave out their expenses for that "
        "exempt income. "
        "For a surviving spouse's grown child, also enter parent_1_id and "
        "the filer’s matching nonzero person_id, and set "
        "parent_provides_over_half_of_support if true. IRC 2(a)(1)(B) "
        "sets the test aside. "
        "The default of zero tests the income amounts as entered."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62#a_13",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_B",
    )
