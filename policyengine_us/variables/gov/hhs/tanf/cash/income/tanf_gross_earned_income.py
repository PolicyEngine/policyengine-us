from policyengine_us.model_api import *


class tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "For seasonal work, enter gross earnings for each month, including "
        "zeros for unpaid months. Annual wages alone spread pay evenly and "
        "cannot identify the months worked."
    )

    adds = "gov.hhs.tanf.cash.income.sources.earned"
