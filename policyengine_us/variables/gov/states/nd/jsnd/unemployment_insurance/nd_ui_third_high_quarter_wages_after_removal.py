from policyengine_us.model_api import *


class nd_ui_third_high_quarter_wages_after_removal(Variable):
    documentation = """
    Third-highest total wages in one base-period quarter, counting only the
    wages left after N.D.C.C. § 52-06-04(2) takes any away. Rank the quarters
    again after taking the wages out. If fewer than three quarters hold wages,
    enter zero. The "Wages left" part of nd_ui says which wages to take out.

    Used only for a claimant who falls short of nd_ui_meets_requalifying_test.
    If the law takes nothing away, enter the amount in
    nd_ui_third_high_quarter_wages here too.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, which can change
    the result.

    Direct input; annual data cannot derive North Dakota base-period quarters.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "North Dakota UI third-highest quarter of the wages left after the law removes any"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = (
        # Base period and wages, then the weekly benefit amount and the removal
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
    )
