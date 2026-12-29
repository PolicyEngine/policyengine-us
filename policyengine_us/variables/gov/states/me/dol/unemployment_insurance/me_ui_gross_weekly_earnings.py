from policyengine_us.model_api import *


class me_ui_gross_weekly_earnings(Variable):
    documentation = """
    Maine UI gross weekly earnings during partial unemployment. This is a
    direct input because PolicyEngine cannot derive it from annual data.
    """

    value_type = float
    entity = Person
    label = "Maine UI gross weekly earnings during partial unemployment"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ME
