from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement._rate_ceiling import (
    rate_ceiling,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_authorized_weekly_hours import (
    input_rows,
)


def reports_no_care(person, period):
    """Whether zero hours or zero days of care are entered for the child.

    If a branch replaces everyone's hours, a zero there for a child who had no
    entry before, beside one who had, can't be told from a missing entry.
    """
    year = period.this_year
    weekly_hours = person("childcare_hours_per_week", year)
    hours_per_day = person("childcare_hours_per_day", year)
    days_per_week = person("childcare_days_per_week", year)
    days_per_month = person("childcare_attending_days_per_month", year)

    def enters_zero(name, amount):
        return (amount == 0) & input_rows(person, name, year, amount)

    no_hours = enters_zero("childcare_hours_per_week", weekly_hours) | (
        (weekly_hours == 0) & enters_zero("childcare_hours_per_day", hours_per_day)
    )
    no_days = (
        (weekly_hours == 0)
        & (days_per_week == 0)
        & (days_per_month == 0)
        & (
            enters_zero("childcare_days_per_week", days_per_week)
            | enters_zero("childcare_attending_days_per_month", days_per_month)
        )
    )
    # A child with no certified hours can still have an extra shift or day of
    # care, which is paid by the hour or the day (5 CCR 18075(a)(2) and (b)(2)).
    category = entered_time_category(person, period)
    extra_care = (days_per_month > 0) & (
        (category == "DAILY") | ((category == "HOURLY") & (hours_per_day > 0))
    )
    return no_days | (no_hours & ~extra_care)


def entered_time_category(person, period):
    category = person("ca_calworks_child_care_time_category", period)
    return np.asarray(category.decode_to_str()).astype(str)


def days_a_week_from_month(person, period, parameters, averages_month=False):
    """The days of care a week that the entered days a month stand for."""
    # Only monthly care averages the month's hours over its weeks. Other care
    # goes by the certified week, which has a whole number of days: 13 days a
    # month are three days a week.
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    days_per_month = person("childcare_attending_days_per_month", period.this_year)
    average_days = days_per_month / p.monthly_care.average_weeks
    whole_days = max_(np.floor(average_days + 0.5), days_per_month > 0)
    return where(averages_month, average_days, whole_days)


def weekly_care_hours(person, period, parameters, averages_month=False):
    """The child's hours of care a week, or zero if no hours are entered."""
    year = period.this_year
    entered_hours = person("childcare_hours_per_week", year)
    hours_per_day = person("childcare_hours_per_day", year)
    # When one child's weekly hours are entered, Core gives the others zero
    # and skips the formula that multiplies days by hours.
    scheduled_hours = hours_per_day * person("childcare_days_per_week", year)
    days_per_week = days_a_week_from_month(person, period, parameters, averages_month)
    return select(
        [
            reports_no_care(person, period),
            entered_hours > 0,
            scheduled_hours > 0,
        ],
        [0, entered_hours, scheduled_hours],
        default=hours_per_day * days_per_week,
    )


def daily_care_hours(person, period, parameters):
    """The child's hours on a day of care, or zero if the entries don't tell."""
    year = period.this_year
    entered_hours = person("childcare_hours_per_day", year)
    entered_days = person("childcare_days_per_week", year)
    days_per_week = where(
        entered_days > 0,
        entered_days,
        days_a_week_from_month(person, period, parameters),
    )
    weekly_hours = weekly_care_hours(person, period, parameters)
    average_hours = where(
        days_per_week > 0, weekly_hours / where(days_per_week > 0, days_per_week, 1), 0
    )
    return where(entered_hours > 0, entered_hours, average_hours)


def monthly_care_days(person, period):
    """The child's days of care a month, or zero if the entries don't tell."""
    days_per_month = person("childcare_attending_days_per_month", period.this_year)
    days_per_week = person("childcare_days_per_week", period.this_year)
    average_days = days_per_week * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    return where(days_per_month > 0, days_per_month, average_days)


def certified_hours(person, period, parameters, category):
    """The child's hours a week, and whether they make the care full-time."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    hours = weekly_care_hours(person, period, parameters, category == "MONTHLY")
    threshold = where(
        category == "WEEKLY",
        p.weekly_care.weekly_child_care_hours_threshold,
        p.monthly_care.weekly_child_care_hours_threshold,
    )
    return hours, hours >= threshold


def billed_time_category(person, period, parameters):
    """The time category entered, or the one that the hours of care call for."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    category = entered_time_category(person, period)
    weekly_hours = weekly_care_hours(person, period, parameters)
    hours_per_day = daily_care_hours(person, period, parameters)
    days_per_month = monthly_care_days(person, period)
    # Hourly care has a limit on its hours. Longer care is paid by the day if
    # it is on a few long days a month, and by the week otherwise.
    too_long = (hours_per_day >= p.hourly_care.daily_child_care_hours_limit) | (
        weekly_hours >= p.hourly_care.weekly_child_care_hours_limit
    )
    few_long_days = (
        (hours_per_day >= p.daily_care.daily_child_care_hours_limit)
        & (days_per_month > 0)
        & (days_per_month <= p.daily_care.child_care_days_limit)
    )
    # Daily care has a limit on its days: more of them are paid by the week.
    many_days = (days_per_month > p.daily_care.child_care_days_limit) & (
        weekly_hours > 0
    )
    category = np.select(
        [
            (category == "HOURLY") & too_long & few_long_days,
            (category == "HOURLY") & too_long,
            (category == "DAILY") & many_days,
        ],
        ["DAILY", "WEEKLY", "WEEKLY"],
        default=category,
    )
    # The tables of 2018 give 0 for part-time license-exempt care by the week or
    # month, because the state set no such ceiling. The ceiling is then the hourly
    # one times the hours of certified need (5 CCR 18074.2(a)(3)).
    hours, full_time = certified_hours(person, period, parameters, category)
    part_time = np.isin(category, ["WEEKLY", "MONTHLY"]) & (hours > 0) & ~full_time
    if part_time.any():
        ceiling = rate_ceiling(person, period, parameters, "PART_TIME_WEEKLY")
        category = np.where(part_time & (ceiling == 0), "HOURLY", category)
    return category


def extra_hours(person, period, parameters):
    """Hours a week that an hourly provider adds to a full-time week."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    full_time_week = (entered_time_category(person, period) == "HOURLY") & (
        billed_time_category(person, period, parameters) == "WEEKLY"
    )
    hours = weekly_care_hours(person, period, parameters)
    return full_time_week * max_(hours - p.hourly_care.extra_hours_threshold, 0)
