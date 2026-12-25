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
        "Only the dependent gross income test uses this amount (IRC 152(d)(1)(B)). "
        "The default of zero tests the income amounts as entered."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62#a_13",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_B",
    )
