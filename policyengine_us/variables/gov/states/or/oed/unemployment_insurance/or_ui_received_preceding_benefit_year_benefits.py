from policyengine_us.model_api import *


class or_ui_received_preceding_benefit_year_benefits(Variable):
    """Direct input for whether benefits were paid in the preceding benefit year; PolicyEngine cannot derive it from annual data."""

    value_type = bool
    entity = Person
    label = "Oregon UI benefits received in preceding benefit year"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
