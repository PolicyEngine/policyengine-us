from policyengine_us.model_api import *


class ri_ui_base_period_wages(Variable):
    """Direct input that PolicyEngine cannot derive from annual data."""

    value_type = float
    entity = Person
    label = "Rhode Island UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.RI
