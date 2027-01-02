from policyengine_us.model_api import *


class de_ui_high_quarter_wages(Variable):
    documentation = """
    Highest total wages paid in one quarter of the base period of the claim
    being modeled. With de_ui_second_high_quarter_wages it sets the weekly
    benefit amount (19 Del. C. § 3313(t)). de_ui_base_period_wages says which
    quarters and which wages to use, assigned federal service included. Count
    all the wages here, even those the law may take away because of an earlier
    claim. What is left after that goes in
    de_ui_high_quarter_wages_after_removal.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, and so can the
    weekly benefit amount.

    Direct input; annual data cannot derive Delaware base-period quarters.
    """

    value_type = float
    entity = Person
    label = "Delaware UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. § 3313(t), weekly benefit amount from the 2 highest quarters
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(3), base period
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        # 19 DE Admin. Code 1202 § 2.0, calendar quarter and wages paid in a quarter
        "https://regulations.delaware.gov/AdminCode/title19/1202",
    )
