from policyengine_us.model_api import *


class sd_ui_high_quarter_wages(Variable):
    documentation = """
    Highest total wages for insured work paid in one quarter of the base period
    of the claim being modeled. sd_ui_base_period_wages says which quarters and
    which wages to use, federal service on a claim based on it included. Count
    all the wages here, even those the law may take away because of an earlier
    claim. What is left after that goes in
    sd_ui_high_quarter_wages_after_removal.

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
    label = "South Dakota UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-2.html",
        "https://sdlegislature.gov/api/Statutes/61-6-4.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
    )
