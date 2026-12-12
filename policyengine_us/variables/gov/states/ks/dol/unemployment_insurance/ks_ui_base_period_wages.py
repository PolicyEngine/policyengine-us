from policyengine_us.model_api import *


class ks_ui_base_period_wages(Variable):
    """Direct input; annual data cannot derive Kansas base-period wages."""

    value_type = float
    entity = Person
    label = "Kansas UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
