from policyengine_us.model_api import *


class wa_ui_second_high_quarter_wages(Variable):
    """Gross wages in the second-highest-paid quarter of the standard base year.

    PolicyEngine cannot derive quarterly wages from annual data, so this
    is a direct input.
    """

    value_type = float
    entity = Person
    label = "Washington UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120"
