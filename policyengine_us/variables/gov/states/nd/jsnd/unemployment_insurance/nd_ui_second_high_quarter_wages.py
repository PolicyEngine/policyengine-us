from policyengine_us.model_api import *


class nd_ui_second_high_quarter_wages(Variable):
    documentation = """
    Second-highest total wages for insured work paid in one quarter of the base
    period of the claim being modeled. nd_ui_base_period_wages says which
    quarters and which wages to use. Count all the wages here, even those the
    law may take away because of an earlier claim. What is left after that goes
    in nd_ui_second_high_quarter_wages_after_removal.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, and so can the
    weekly benefit amount.

    Direct input; annual data cannot derive North Dakota base-period quarters.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "North Dakota UI second-highest-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
    )
