from policyengine_us.model_api import *


class ks_ui_quarters_with_wages(Variable):
    """Direct input; annual data cannot derive Kansas quarterly wage history."""

    value_type = int
    entity = Person
    label = "Kansas UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
