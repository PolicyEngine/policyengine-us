from policyengine_us.model_api import *


class ak_ui_second_high_quarter_wages(Variable):
    """Direct input PolicyEngine cannot derive from annual data."""

    value_type = float
    entity = Person
    label = "Alaska UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
