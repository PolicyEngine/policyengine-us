from policyengine_us.model_api import *


class dc_ui_base_period_wages_after_removal(Variable):
    documentation = """
    Total base-period wages left after D.C. Code § 51-107(c)(2) takes any
    away. Enter the amount left, not the amount taken out. The "Wages left"
    part of dc_ui says which wages to take out.

    Used only for a claimant who falls short of dc_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing. If the law takes nothing away,
    enter the amount in dc_ui_base_period_wages here too.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, which can change
    the result.

    Direct input; annual data cannot derive base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "District of Columbia UI base period wages left after the law removes some"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
    )
