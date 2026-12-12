from policyengine_us.model_api import *


class nc_ui_claim_month(Variable):
    """Calendar month in which the claim was filed, from 1 through 12.

    This is a direct input PolicyEngine cannot derive from annual data.
    If omitted, the calculation uses the rules applicable in January.
    """

    value_type = int
    entity = Person
    label = "North Carolina UI claim filing month"
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html"
    defined_for = StateCode.NC
