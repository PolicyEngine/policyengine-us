from policyengine_us.model_api import *


class tx_ui_base_period_wages(Variable):
    """Total benefit wage credits in the claim's base period.

    Include covered wages and final wage orders credited to the base period.
    Exclude wages already used to qualify for regular benefits. This is a
    direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Texas UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.201.htm#201.011",
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.004",
    )
