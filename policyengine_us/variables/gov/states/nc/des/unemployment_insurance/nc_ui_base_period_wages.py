from policyengine_us.model_api import *


class nc_ui_base_period_wages(Variable):
    """Covered wages paid in the standard base period (G.S. 96-1(b)(3)).

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "North Carolina UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html"
    defined_for = StateCode.NC
