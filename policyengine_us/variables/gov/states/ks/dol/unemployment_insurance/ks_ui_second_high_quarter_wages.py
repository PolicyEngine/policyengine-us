from policyengine_us.model_api import *


class ks_ui_second_high_quarter_wages(Variable):
    """Direct input; annual data cannot derive Kansas base-period quarters."""

    value_type = float
    entity = Person
    label = "Kansas UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
