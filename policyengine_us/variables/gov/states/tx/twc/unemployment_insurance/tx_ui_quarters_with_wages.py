from policyengine_us.model_api import *


class tx_ui_quarters_with_wages(Variable):
    """Number of base period calendar quarters with benefit wage credits.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Texas UI base period quarters with wages"
    unit = "quarter"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = ("https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.021",)
