from policyengine_us.model_api import *


class dc_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period quarters in which covered wages were received, for
    the claim being modeled. dc_ui_base_period_wages says which quarters and
    which wages to use, and which to leave out. Count all of them here, even
    those the law may take away because of an earlier claim. What is left after
    that goes in dc_ui_quarters_with_wages_after_removal.

    A later year without its own value keeps the last number entered.

    Direct input, zero by default; annual data cannot derive the number of
    quarters with wages.
    """

    value_type = int
    entity = Person
    label = "District of Columbia UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
