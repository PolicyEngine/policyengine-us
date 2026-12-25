from policyengine_us.model_api import *


class or_ui_base_period_hours(Variable):
    """Hours worked in subject employment in the same base year as the wages.

    Include any quarters added by an extension under ORS 657.170. PolicyEngine
    cannot derive this input from annual data.
    """

    value_type = float
    entity = Person
    label = "Oregon UI base-period hours"
    unit = "hour"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
