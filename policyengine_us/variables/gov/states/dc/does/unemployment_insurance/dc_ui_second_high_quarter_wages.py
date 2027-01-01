from policyengine_us.model_api import *


class dc_ui_second_high_quarter_wages(Variable):
    documentation = """
    Second-highest total covered wages received in one quarter of the base
    period of the claim being modeled. No D.C. formula reads this input, so it
    changes no result and can stay at zero. If you do enter it, use the
    quarters and wages that dc_ui_base_period_wages describes. In a later year
    without its own value, it grows with incomes.

    Direct input, zero by default; annual data cannot derive quarterly wages.
    """

    value_type = float
    entity = Person
    label = "District of Columbia UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
