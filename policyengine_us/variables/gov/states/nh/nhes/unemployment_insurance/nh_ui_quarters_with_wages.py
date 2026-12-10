from policyengine_us.model_api import *


class nh_ui_quarters_with_wages(Variable):
    """Direct input for number of base-period quarters with wages. PolicyEngine cannot derive this weekly or
    quarterly figure from annual data. It defaults to zero and must be supplied.
    """

    value_type = int
    entity = Person
    label = "New Hampshire UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm"
