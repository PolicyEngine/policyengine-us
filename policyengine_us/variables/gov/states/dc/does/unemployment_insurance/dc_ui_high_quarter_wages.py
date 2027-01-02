from policyengine_us.model_api import *


class dc_ui_high_quarter_wages(Variable):
    documentation = """
    Highest total covered wages received in one quarter of the base period of
    the claim being modeled. dc_ui_base_period_wages says which quarters and
    which wages to use, and which to leave out. Count all of them here, even
    those the law may take away because of an earlier claim. What is left after
    that goes in dc_ui_high_quarter_wages_after_removal.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, and so can the
    weekly benefit amount.

    Direct input, zero by default; annual data cannot derive quarterly wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "District of Columbia UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
