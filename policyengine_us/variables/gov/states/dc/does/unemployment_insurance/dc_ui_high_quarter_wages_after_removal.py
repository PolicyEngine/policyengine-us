from policyengine_us.model_api import *


class dc_ui_high_quarter_wages_after_removal(Variable):
    documentation = """
    Highest total wages received in one base-period quarter, counting only the
    wages left after D.C. Code § 51-107(c)(2) takes any away. This can be a
    different quarter from the one in dc_ui_high_quarter_wages. The "Wages
    left" part of dc_ui says which wages to take out.

    Used only for a claimant who falls short of dc_ui_meets_requalifying_test.
    Left at zero, it counts as blank. The model then works it out if the other
    entries settle what the claim pays, as dc_ui explains, and otherwise refuses the
    claim.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, and so can the
    weekly benefit amount.

    Direct input; annual data cannot derive quarterly wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "District of Columbia UI highest quarter of the wages left"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
