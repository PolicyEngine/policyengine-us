from policyengine_us.model_api import *


class dc_ui_high_quarter_wages_after_removal(Variable):
    documentation = """
    Highest total wages received in one base-period quarter, counting only the
    wages left after D.C. Code § 51-107(c)(2) takes any away. This can be a
    different quarter from the one in dc_ui_high_quarter_wages. The "Wages
    left" part of dc_ui says which wages to take out.

    Used only for a claimant who falls short of dc_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing, unless the total left is all of
    dc_ui_base_period_wages. If the law takes nothing away,
    enter the amount in dc_ui_high_quarter_wages here too.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes, and so can the weekly
    benefit amount.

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
