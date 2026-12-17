from policyengine_us.model_api import *


class md_ui_base_period_wages(Variable):
    """Total covered wages paid during the standard base period.

    This is a direct input because PolicyEngine cannot derive the wages paid
    in the claimant's base period from annual data.
    """

    value_type = float
    entity = Person
    label = "Maryland UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1"
