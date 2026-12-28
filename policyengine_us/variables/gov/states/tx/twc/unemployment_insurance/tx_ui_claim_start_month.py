from policyengine_us.model_api import *


class tx_ui_claim_start_month(Variable):
    """Month (1–12) in which the modeled year's claim became effective.

    Use the month of the effective Sunday. A value of 0 applies the
    start-of-year limits. This is a direct input PolicyEngine cannot derive
    from annual data.
    """

    value_type = int
    entity = Person
    label = "Texas UI claim effective month"
    unit = "month"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.TX
    reference = (
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.201.htm#201.011",
        "https://tcss.legis.texas.gov/resources/LA/htm/LA.207.htm#207.002",
        "https://www.twc.texas.gov/programs/unemployment-benefits/eligibility-benefit-amounts",
    )
