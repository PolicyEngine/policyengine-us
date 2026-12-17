from policyengine_us.model_api import *


class nc_ui_last_two_quarters_wages(Variable):
    """Covered wages paid in the last two completed base-period quarters.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "North Carolina UI last two base-period quarters' wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html"
    defined_for = StateCode.NC
