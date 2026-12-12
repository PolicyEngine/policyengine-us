from policyengine_us.model_api import *


class ak_ui_gross_weekly_earnings(Variable):
    """Direct input PolicyEngine cannot derive from annual data."""

    value_type = float
    entity = Person
    label = "Alaska UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
