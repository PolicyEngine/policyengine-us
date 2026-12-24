from policyengine_us.model_api import *


class tx_ui_gross_weekly_earnings(Variable):
    """Gross wages earned during a claimed week of unemployment.

    The annual formula treats this weekly amount as constant across claimed
    weeks. This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Texas UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = ("https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.003",)
