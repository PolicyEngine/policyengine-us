from policyengine_us.model_api import *


class ks_ui_high_quarter_wages_after_removal(Variable):
    documentation = """
    Highest total wages in one base-period quarter, counting only the wages
    left after K.S.A. 44-705(e) takes some away. This can be a different
    quarter from the one in ks_ui_high_quarter_wages. The "Wages left" part of
    ks_ui says which wages to take out.

    Used only for a claimant who falls short of ks_ui_meets_requalifying_test.
    Left at zero, it counts as blank. The model then works it out if the other
    entries settle what the claim pays, as ks_ui explains, and otherwise refuses the
    claim.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, and so can the
    weekly benefit amount.

    Direct input; annual data cannot derive Kansas base-period quarters.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "Kansas UI highest quarter of the wages left after the law removes some"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )
