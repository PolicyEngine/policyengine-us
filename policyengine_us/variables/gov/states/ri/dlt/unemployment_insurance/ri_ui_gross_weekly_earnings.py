from policyengine_us.model_api import *


class ri_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings in a week of unemployment. The model applies this one weekly
    amount to every week, the waiting week included. This is a direct input
    that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.RI
