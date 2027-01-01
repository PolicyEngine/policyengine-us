from policyengine_us.model_api import *


class nh_ui_gross_weekly_earnings(Variable):
    """Direct input for gross earnings in a week of unemployment. PolicyEngine cannot derive this weekly or
    quarterly figure from annual data. It defaults to zero and must be supplied.
    """

    value_type = float
    entity = Person
    label = "New Hampshire UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-14.htm"
