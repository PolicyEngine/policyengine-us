from policyengine_us.model_api import *


class ut_ccap_current_weekly_hours(Variable):
    value_type = float
    entity = Person
    label = "Utah CCAP current average weekly work hours"
    definition_period = MONTH
    quantity_type = STOCK
    unit = "hour"
    default_value = -1
    defined_for = StateCode.UT
    documentation = (
        "At application or review, enter the current average week for a changed "
        "schedule with one source of work. Zero means no hours and -1 means "
        "unstated. Supply job hours and gross pay for that month or business "
        "hours and net profits for each of the three preceding months. For an "
        "unchanged week use weekly_hours_worked_before_lsr. For mixed work "
        "also enter ut_ccap_weekly_self_employment_hours."
    )
    reference = "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65"
