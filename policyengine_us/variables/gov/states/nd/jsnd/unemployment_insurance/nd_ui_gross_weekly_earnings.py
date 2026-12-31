from policyengine_us.model_api import *


class nd_ui_gross_weekly_earnings(Variable):
    documentation = """
    Wages payable for a claimed week of partial unemployment, before
    deductions. The model uses the same amount for every claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    Direct input; annual data cannot derive earnings for a claimed week.
    """

    value_type = float
    entity = Person
    label = "North Dakota UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=9",)
