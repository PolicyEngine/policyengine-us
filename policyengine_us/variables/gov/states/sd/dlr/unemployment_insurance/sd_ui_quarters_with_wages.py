from policyengine_us.model_api import *


class sd_ui_quarters_with_wages(Variable):
    """Direct input for South Dakota UI number of base-period quarters with wages; PolicyEngine cannot derive
    this claim-specific amount from annual data.
    """

    value_type = int
    entity = Person
    label = "South Dakota UI number of base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
