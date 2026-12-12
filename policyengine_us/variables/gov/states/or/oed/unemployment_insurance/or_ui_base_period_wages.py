from policyengine_us.model_api import *


class or_ui_base_period_wages(Variable):
    """Direct input for total wages in the base year, including any quarters an ORS 657.170 extension adds; PolicyEngine cannot derive it from annual data."""

    value_type = float
    entity = Person
    label = "Oregon UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
