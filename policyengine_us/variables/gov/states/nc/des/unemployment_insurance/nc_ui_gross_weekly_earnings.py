from policyengine_us.model_api import *


class nc_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages earned during a claimed week. The model assumes the same amount
    in every claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "North Carolina UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html"
    defined_for = StateCode.NC
