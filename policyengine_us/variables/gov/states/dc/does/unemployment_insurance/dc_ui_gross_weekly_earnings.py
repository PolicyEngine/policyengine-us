from policyengine_us.model_api import *


class dc_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings for a claimed week. The model uses the same amount for every
    claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    Direct input, zero by default; annual data cannot derive weekly earnings.
    """

    value_type = float
    entity = Person
    label = "District of Columbia UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
