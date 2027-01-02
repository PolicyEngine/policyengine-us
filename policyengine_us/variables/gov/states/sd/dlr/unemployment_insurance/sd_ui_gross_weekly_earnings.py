from policyengine_us.model_api import *


class sd_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings for a claimed week. The model uses the same amount for every
    claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    Direct input; annual data cannot derive earnings for a claimed week.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
