from policyengine_us.model_api import *


class sd_ui_high_quarter_wages_after_removal(Variable):
    documentation = """
    Highest total wages in one base-period quarter, counting only the wages
    left after SDCL § 61-6-36 takes any away. This can be a different quarter
    from the one in sd_ui_high_quarter_wages. The "Wages left" part of sd_ui
    says which wages to take out.

    Used only for a claimant who falls short of sd_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing, unless the total left is all of
    sd_ui_base_period_wages. If the law takes nothing away,
    enter the amount in sd_ui_high_quarter_wages here too.

    For a claim that continues past January 1, leave the new year out, and enter
    the day the benefit year began as a negative number. The amount then stays as
    it is. Without that day it grows with incomes, and so can the weekly benefit
    amount. sd_ui explains.

    Direct input; annual data cannot derive South Dakota base-period quarters.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = (
        "South Dakota UI highest quarter of the wages left after the law removes some"
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
        "https://sdlegislature.gov/api/Statutes/61-6-2.html",
        "https://sdlegislature.gov/api/Statutes/61-6-4.html",
    )
