from policyengine_us.model_api import *


class nc_ui_disaster_related_unemployment(Variable):
    """Whether the claim is directly due to a qualifying federal disaster.

    This is a direct input PolicyEngine cannot derive from annual data.
    The declaration must authorize federal Disaster Unemployment Assistance.
    """

    value_type = bool
    entity = Person
    label = "North Carolina UI unemployment due to a federally declared disaster"
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-1.html",
    )
    defined_for = StateCode.NC
