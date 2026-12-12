from policyengine_us.model_api import *


class dc_ui_gross_weekly_earnings(Variable):
    """District of Columbia UI gross weekly earnings. This is a direct input because
    PolicyEngine cannot derive weekly earnings from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "District of Columbia UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
