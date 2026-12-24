from policyengine_us.model_api import *


class sd_ui_second_high_quarter_wages(Variable):
    """Direct input for South Dakota UI second-highest-quarter wages; PolicyEngine cannot derive
    this claim-specific amount from annual data.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI second-highest-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
