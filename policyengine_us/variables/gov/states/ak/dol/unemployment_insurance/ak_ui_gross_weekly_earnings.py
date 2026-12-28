from policyengine_us.model_api import *


class ak_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings in each week claimed. One amount applies to every week.

    For a claim that continues past January 1, enter the amount again for the
    new year, even if it has not changed. Left out, it grows with incomes,
    which can lower the payments.

    Direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Alaska UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
