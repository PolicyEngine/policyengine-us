from policyengine_us.model_api import *


class wa_ui_base_period_wages(Variable):
    """Gross covered wages in the standard base year.

    The standard base year is the first four of the last five completed
    calendar quarters before the benefit year starts. PolicyEngine cannot
    derive these wages from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "Washington UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.020",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120",
    )
