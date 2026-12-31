from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_authorized_weekly_hours import (
    input_rows,
)


def reports_no_care(person, period):
    """Whether someone entered zero hours of care a week for the child.

    If a branch replaces everyone's hours, a zero there for a child who had no
    entry before, beside one who had, can't be told from a missing entry.
    """
    year = period.this_year
    hours = person("childcare_hours_per_week", year)
    entered = input_rows(person, "childcare_hours_per_week", year, hours)
    return entered & (hours == 0)


def weekly_care_hours(person, period, parameters):
    """The child's hours of care a week, or zero if no hours are entered."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    year = period.this_year
    entered_hours = person("childcare_hours_per_week", year)
    hours_per_day = person("childcare_hours_per_day", year)
    # When one child's weekly hours are entered, Core gives the others zero
    # and skips the formula that multiplies days by hours.
    scheduled_hours = hours_per_day * person("childcare_days_per_week", year)
    # Days a month are the year's average, so spread them over the average
    # month. The state does this for monthly care. For weekly care it goes by
    # the certified week, which this estimates.
    monthly_hours = hours_per_day * person("childcare_attending_days_per_month", year)
    return select(
        [
            reports_no_care(person, period),
            entered_hours > 0,
            scheduled_hours > 0,
        ],
        [0, entered_hours, scheduled_hours],
        default=monthly_hours / p.monthly_care.average_weeks,
    )


def billed_time_category(person, period, parameters):
    """The time category entered, or weekly if the hours rule out hourly care."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    category = person("ca_calworks_child_care_time_category", period)
    category = np.asarray(category.decode_to_str()).astype(str)
    hours_per_day = person("childcare_hours_per_day", period.this_year)
    too_long = (hours_per_day >= p.hourly_care.daily_child_care_hours_limit) | (
        weekly_care_hours(person, period, parameters)
        >= p.hourly_care.weekly_child_care_hours_limit
    )
    return np.where((category == "HOURLY") & too_long, "WEEKLY", category)
