from policyengine_us.model_api import *


class sd_ui_gross_weekly_earnings(Variable):
    """Direct input for South Dakota UI gross weekly earnings; PolicyEngine cannot derive
    this claim-specific amount from annual data.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
