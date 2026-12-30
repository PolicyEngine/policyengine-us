"""Reconcile care-hour inputs for binary daily and weekly pricing categories."""

from policyengine_us.model_api import MONTHS_IN_YEAR, WEEKS_IN_YEAR, np, where

DAYS_IN_WEEK = 7


def _care_days_per_week(person, period, most_weekdays):
    """Prefer weekly attendance; otherwise annualize monthly attendance.

    Approximate a month of 20 to most_weekdays days as a five-day week, so a
    schedule on the threshold stays there. Keep fractional averages otherwise.
    """
    weekly_days = person("childcare_days_per_week", period.this_year)
    monthly_days = person("childcare_attending_days_per_month", period.this_year)
    derived_days = monthly_days * MONTHS_IN_YEAR / WEEKS_IN_YEAR
    weekday_month = (monthly_days >= 20) & (monthly_days <= most_weekdays)
    rounded_days = where(weekday_month, 5, derived_days)
    return where(weekly_days > 0, weekly_days, rounded_days)


def childcare_hours_for_daily_schedule(person, period, *, require_days=False):
    """Use daily hours or convert weekly hours for a binary pricing category.

    With no reported attendance frequency, the weekly hours give an upper
    bound on hours in any single care day (care occurs on at least one day
    per week): classify as part day only when that bound is in the state's
    part-day range. Where unknown hours default to part time, require_days
    prevents treating this bound as a full-time authorization. This bound is not
    actual daily care hours and must not be used for hourly payments or
    attendance calculations. These conversions are local to pricing: shared
    input variables stay intact.

    A single month can hold 23 weekdays, so 23 days still means five a week.
    """
    daily_hours = person("childcare_hours_per_day", period.this_year)
    weekly_hours = person("childcare_hours_per_week", period.this_year)
    days = _care_days_per_week(person, period, most_weekdays=23)
    converted_hours = np.divide(
        weekly_hours,
        days,
        out=where(require_days, 0, weekly_hours),
        where=days > 0,
    )
    return where(daily_hours > 0, daily_hours, converted_hours)


def childcare_hours_for_weekly_schedule(person, period):
    """Use weekly hours or convert daily hours for a binary pricing category.

    With no reported attendance frequency, seven days gives an upper bound:
    classify as part time only when that bound is in the state's part-time range.
    Otherwise retain full-time pricing. This bound is not actual care hours
    and must not be used for hourly payments or attendance calculations.

    Attendance averages over the year, so 23 days a month (276 a year) is more
    than five a week and keeps its fractional average.
    """
    weekly_hours = person("childcare_hours_per_week", period.this_year)
    daily_hours = person("childcare_hours_per_day", period.this_year)
    days = _care_days_per_week(person, period, most_weekdays=22)
    converted_hours = daily_hours * where(days > 0, days, DAYS_IN_WEEK)
    return where(weekly_hours > 0, weekly_hours, converted_hours)
