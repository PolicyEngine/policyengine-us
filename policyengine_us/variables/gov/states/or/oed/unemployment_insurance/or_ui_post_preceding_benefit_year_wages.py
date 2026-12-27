from policyengine_us.model_api import *


class or_ui_post_preceding_benefit_year_wages(Variable):
    """Direct input for wages for service after the preceding benefit year began; PolicyEngine cannot derive it from annual data."""

    value_type = float
    entity = Person
    label = "Oregon UI wages since preceding benefit year began"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"
