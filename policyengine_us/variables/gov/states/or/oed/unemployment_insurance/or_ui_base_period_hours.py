from policyengine_us.model_api import *


class or_ui_base_period_hours(Variable):
    """Direct input for hours worked in subject employment in the standard base year; PolicyEngine cannot derive it from annual data."""

    value_type = float
    entity = Person
    label = "Oregon UI base-period hours"
    unit = "hour"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
