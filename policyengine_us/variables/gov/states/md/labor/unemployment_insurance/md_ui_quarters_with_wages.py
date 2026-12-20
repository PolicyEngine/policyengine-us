from policyengine_us.model_api import *


class md_ui_quarters_with_wages(Variable):
    """Number of standard base-period quarters in which covered wages were paid.

    This is a direct input because PolicyEngine cannot derive the number of
    quarters with covered wages from annual data.
    """

    value_type = int
    entity = Person
    label = "Maryland UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1"
