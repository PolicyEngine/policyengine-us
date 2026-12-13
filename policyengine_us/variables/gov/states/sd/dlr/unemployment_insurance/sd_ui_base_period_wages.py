from policyengine_us.model_api import *


class sd_ui_base_period_wages(Variable):
    """Direct input for South Dakota UI base-period wages; PolicyEngine cannot derive
    this claim-specific amount from annual data.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
