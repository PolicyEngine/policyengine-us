from policyengine_us.model_api import *


class wa_ui_gross_weekly_earnings(Variable):
    """Gross remuneration payable for a claimed week of partial unemployment.

    This stores a weekly amount. PolicyEngine cannot derive weekly earnings
    for a claim from annual data, so this is a direct input.
    """

    value_type = float
    entity = Person
    label = "Washington UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.130"
