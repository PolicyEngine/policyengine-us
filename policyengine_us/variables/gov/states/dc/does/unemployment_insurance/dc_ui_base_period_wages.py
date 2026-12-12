from policyengine_us.model_api import *


class dc_ui_base_period_wages(Variable):
    """District of Columbia UI base period wages. This is a direct input because
    PolicyEngine cannot derive base-period wages from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "District of Columbia UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
