from policyengine_us.model_api import *


class dc_ui_quarters_with_wages(Variable):
    """District of Columbia UI quarters with wages. This is a direct input because
    PolicyEngine cannot derive the number of quarters with wages from annual data. It defaults to zero.
    """

    value_type = int
    entity = Person
    label = "District of Columbia UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
