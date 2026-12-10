from policyengine_us.model_api import *


class ak_ui_quarters_with_wages(Variable):
    """Direct input PolicyEngine cannot derive from annual data."""

    value_type = int
    entity = Person
    label = "Alaska UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
