from policyengine_us.model_api import *


class ks_ui_gross_weekly_earnings(Variable):
    """Direct input; annual data cannot derive earnings for a claimed week."""

    value_type = float
    entity = Person
    label = "Kansas UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
