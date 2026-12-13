from policyengine_us.model_api import *


class tx_ui_high_quarter_wages(Variable):
    """Covered wages in the highest quarter of the claim's base period.

    Supply uncapped wages, including any final wage order credited to that
    quarter. This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Texas UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.201.htm#201.011",
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.002",
    )
