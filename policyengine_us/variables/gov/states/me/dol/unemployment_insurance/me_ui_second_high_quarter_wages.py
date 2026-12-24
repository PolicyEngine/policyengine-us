from policyengine_us.model_api import *


class me_ui_second_high_quarter_wages(Variable):
    documentation = """
    Maine UI second-highest base-period quarter wages. This is a direct input
    because PolicyEngine cannot derive it from annual data.
    me_ui_base_period_wages says which quarters to use, and which wages to
    include and to leave out.
    """

    value_type = float
    entity = Person
    label = "Maine UI second-highest base-period quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ME
