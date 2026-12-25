from policyengine_us.model_api import *


class la_ui_second_high_quarter_wages(Variable):
    documentation = """
    Wages paid in the base-period quarter with the second-highest wages, under
    the rules in la_ui_base_period_wages. No Louisiana formula reads this
    amount. It is a direct input that PolicyEngine cannot derive from annual
    data.
    """

    value_type = float
    entity = Person
    label = "Louisiana UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA
