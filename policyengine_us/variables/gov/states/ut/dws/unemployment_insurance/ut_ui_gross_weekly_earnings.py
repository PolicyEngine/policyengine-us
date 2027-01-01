from policyengine_us.model_api import *


class ut_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings for work performed in one representative claimed week. Enter
    weekly, not annual, earnings; the model applies this same amount to every
    claimed week.

    Report earnings in the week the work is performed, which may differ from
    the week they are paid (R994-401-301(3)). Leave out a grant paid as public
    assistance, which Utah Code § 35A-4-401(3)(c) excludes from wages. The
    first 30% of the weekly benefit amount is disregarded, and earnings equal
    to or more than the weekly benefit amount leave no payment for the week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input: PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, which means no earnings in
    the claimed weeks.
    """

    value_type = float
    entity = Person
    label = "Utah UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-301",
        "https://jobs.utah.gov/ui/jobseeker/claimantguide.pdf#page=12",
    )
