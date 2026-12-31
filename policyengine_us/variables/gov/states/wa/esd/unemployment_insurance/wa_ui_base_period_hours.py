from policyengine_us.model_api import *


class wa_ui_base_period_hours(Variable):
    """Hours in which the claimant earned wages in covered base-year employment.

    PolicyEngine cannot derive base-year hours from annual data, so this is a
    direct input.
    """

    value_type = float
    entity = Person
    label = "Washington UI covered base period hours"
    unit = "hour"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030"
