from policyengine_us.model_api import *


class wa_ui_claim_effective_day(Variable):
    """Day of the calendar year on which the claimant's benefit year begins.

    January 1 is day 1. Supply the effective Sunday of the claim. A zero
    input uses the limits in force on January 1 for the whole claim.
    PolicyEngine cannot derive the claim date from annual data, so this is a
    direct input.
    """

    value_type = int
    entity = Person
    label = "Washington UI claim effective day of the year"
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120",
        "https://app.leg.wa.gov/wac/default.aspx?cite=192-100-035",
    )
