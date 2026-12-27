from policyengine_us.model_api import *


class nh_ui_second_high_quarter_wages(Variable):
    """Direct input for wages in the second-highest base-period quarter. PolicyEngine cannot derive this weekly or
    quarterly figure from annual data. It defaults to zero and must be supplied.
    """

    value_type = float
    entity = Person
    label = "New Hampshire UI second-high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm"
