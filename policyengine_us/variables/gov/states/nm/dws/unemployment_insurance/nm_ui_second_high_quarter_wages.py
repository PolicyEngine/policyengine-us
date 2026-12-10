from policyengine_us.model_api import *


class nm_ui_second_high_quarter_wages(Variable):
    """Direct claimant input that PolicyEngine cannot derive from annual data."""

    value_type = float
    entity = Person
    label = "New Mexico UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NM
