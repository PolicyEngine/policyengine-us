from policyengine_us.model_api import *


class ks_ui_high_quarter_wages(Variable):
    documentation = """
    Highest total wages for insured work paid in one quarter of the base period
    of the claim being modeled. ks_ui_base_period_wages says which quarters and
    which wages to use, assigned federal service included. Count all the wages
    here, even those the law may take away because of an earlier claim. What is
    left after that goes in ks_ui_high_quarter_wages_after_removal.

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
    label = "Kansas UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
    )
