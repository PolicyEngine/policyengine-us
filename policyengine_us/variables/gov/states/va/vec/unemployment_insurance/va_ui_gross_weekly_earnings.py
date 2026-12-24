from policyengine_us.model_api import *


class va_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages payable for a week of partial unemployment in Virginia.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input because PolicyEngine cannot derive weekly wages from
    annual data. The annual calculation applies this amount to every claimed
    week.
    """

    value_type = float
    entity = Person
    label = "Virginia UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-603/",
    )
