from policyengine_us.model_api import *


class ks_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings for a claimed week. The model uses the same amount for every
    claimed week.

    If earnings differ from week to week, leave out weeks with earnings of the
    weekly benefit amount or more, here and in weeks_unemployed: nothing is
    paid for them. Count each paid week's earnings as at least a quarter of
    the weekly benefit amount, because earnings up to that quarter don't lower
    a payment, and enter the average. At a $400 weekly benefit amount, weeks
    with $0 and $300 pay $600. They count as $100 and $300, and $200 in each
    week pays the same $600, while the plain average of $150 pays $700. Leave
    the unpaid waiting week, and weeks after the benefits run out, out of the
    average. Still count a waiting week of this year in weeks_unemployed.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Enter zero or set ks_ui_earnings_stopped for the
    new year if work ended. This year's own entry takes precedence. Otherwise
    omitted earnings grow with incomes. Enter the old year's
    amount too. Left out, the weeks before January 1 count as paid in full.

    Direct input; annual data cannot derive earnings for a claimed week.
    """

    value_type = float
    entity = Person
    label = "Kansas UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
