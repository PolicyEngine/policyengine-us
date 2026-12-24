from policyengine_us.model_api import *


class dc_ui_base_period_wages_after_removal(Variable):
    documentation = """
    Total base-period wages left after D.C. Code § 51-107(c)(2) takes some
    away. Enter the amount left, not the amount taken out. The "Wages left"
    part of dc_ui says which wages to take out.

    Used only for a claimant who falls short of dc_ui_meets_requalifying_test.
    Left at zero, that claimant gets nothing. If the law takes nothing away,
    enter the amount in dc_ui_base_period_wages here too.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes, which can change the result.

    Direct input; annual data cannot derive base-period wages.
    """

    value_type = float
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
