from policyengine_us.model_api import *


class de_ui_second_high_quarter_wages_after_removal(Variable):
    documentation = """
    Second-highest total wages in one base-period quarter, counting only the
    wages left after 19 Del. C. § 3315(6)b. takes any away. This can be a
    different quarter from the one in de_ui_second_high_quarter_wages. The
    "Wages left" part of de_ui says which wages to take out. Enter zero if only
    one quarter still holds wages.

    Used only for a claimant who falls short of de_ui_meets_requalifying_test.
    Left at zero while the total left is above the highest quarter left, that
    claimant gets nothing, unless the total left is all of
    de_ui_base_period_wages. If the law takes nothing away, enter the amount in
    de_ui_second_high_quarter_wages here too.

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, which can change
    the result.

    Direct input; annual data cannot derive Delaware base-period quarters.
    """

    value_type = float
    entity = Person
    label = "Delaware UI second highest quarter of wages left after the law removes any"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. §§ 3313(t), 3313(o) and 3315(6)
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(3), base period
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
    )
