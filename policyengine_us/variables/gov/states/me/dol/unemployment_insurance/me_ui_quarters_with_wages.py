from policyengine_us.model_api import *


class me_ui_quarters_with_wages(Variable):
    """Maine UI number of base-period quarters with wages. This is a direct input because PolicyEngine cannot
    derive it from annual data.
    """

    value_type = int
    entity = Person
    label = "Maine UI number of base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ME
