from policyengine_us.model_api import *


class me_ui_base_period_wages(Variable):
    """Maine UI total base-period wages. This is a direct input because PolicyEngine cannot
    derive it from annual data.
    """

    value_type = float
    entity = Person
    label = "Maine UI total base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ME
