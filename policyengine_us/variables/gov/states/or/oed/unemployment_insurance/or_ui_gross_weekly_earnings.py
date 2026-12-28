from policyengine_us.model_api import *


class or_ui_gross_weekly_earnings(Variable):
    """Direct input for gross earnings for the partial-unemployment week; PolicyEngine cannot derive it from annual data."""

    value_type = float
    entity = Person
    label = "Oregon UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
