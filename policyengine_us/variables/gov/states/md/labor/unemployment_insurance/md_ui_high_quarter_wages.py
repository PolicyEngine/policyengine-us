from policyengine_us.model_api import *


class md_ui_high_quarter_wages(Variable):
    """Covered wages paid in the highest-paid quarter of the standard base period.

    This is a direct input because PolicyEngine cannot derive wages paid in
    a specific calendar quarter from annual data.
    """

    value_type = float
    entity = Person
    label = "Maryland UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1"
