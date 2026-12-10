from policyengine_us.model_api import *


class ri_ui_quarters_with_wages(Variable):
    """Direct input that PolicyEngine cannot derive from annual data."""

    value_type = int
    entity = Person
    label = "Rhode Island UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.RI
