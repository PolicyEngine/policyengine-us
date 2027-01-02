from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care._newest_category import (
    newest_category,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement._rate_ceiling import (
    rate_ceiling,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_authorized_weekly_hours import (
    input_rows,
)


class CareSchedule(NamedTuple):
    """A child's schedule of care. A zero is a part that the entries don't tell."""

    hours_per_day: np.ndarray
    days_per_week: np.ndarray
    hours_per_week: np.ndarray
    days_per_month: np.ndarray
    hours_per_month: np.ndarray
    # The month's hours divided by its weeks, which monthly care goes by.
    average_weekly_hours: np.ndarray
    # Whether the hours are only the fewest that a day of daily care can have.
    fewest_hours: np.ndarray
    # Whether the newest year's entries leave the schedule open and lack a part
    # that an older year has. All then count as they are, in the unit entered.
    mixed_years: np.ndarray


class Entry(NamedTuple):
    """An entry for each child, and whether there is one."""

    value: np.ndarray
    entered: np.ndarray


ENTRIES = {
    "hours_per_week": "childcare_hours_per_week",
    "hours_per_day": "childcare_hours_per_day",
    "days_per_week": "childcare_days_per_week",
    "days_per_month": "childcare_attending_days_per_month",
}


def first_known(*values):
    return select([value > 0 for value in values], values, default=0)


def divide(amount, by):
    return where(by > 0, amount / where(by > 0, by, 1), 0)


def whole_days_a_week(days_per_month, average_weeks):
    """A certified week has a whole number of days: 13 a month are three a week."""
    average_days = days_per_month / average_weeks
    return max_(np.floor(average_days + 0.5), days_per_month > 0)


def entries_by_year(person, year):
    """What is entered for each child in each year up to this one, oldest first.

    Core carries an entry to later years, until anyone in the simulation enters
    a newer one. The others are then blank, so read each year's entries here.
    Core never carries the hours a week, because they have a formula.
    """
    simulation = person.simulation
    earlier = {}
    for name, variable in ENTRIES.items():
        holder = simulation.get_holder(variable)
        for known in holder.get_input_periods(simulation.branch_name):
            if known.start < year.start:
                earlier.setdefault(known.start, {})[name] = known
    blank = Entry(np.zeros(person.count), np.zeros(person.count, dtype=bool))
    ever_entered = dict.fromkeys(ENTRIES, blank.entered)
    for start in sorted(earlier):
        entries = dict.fromkeys(ENTRIES, blank)
        for name, known in earlier[start].items():
            value = person(ENTRIES[name], known)
            entered = input_rows(person, ENTRIES[name], known, value)
            entries[name] = Entry(where(entered, value, 0), entered)
            ever_entered[name] = ever_entered[name] | entered
        yield entries
    entries = {}
    for name, variable in ENTRIES.items():
        value = person(variable, year)
        entered = input_rows(person, variable, year, value)
        # The formula's days times hours aren't an entry of the hours a week.
        if name != "hours_per_week":
            entered = entered | ((value != 0) & ~ever_entered[name])
        entries[name] = Entry(where(entered, value, 0), entered)
    yield entries


def newest_entries(person, year):
    """What counts for each child: the entries of the newest year that has any.

    Entries of different years aren't put together into one schedule, because
    they don't tell whether the rest has stayed the same.
    Also returns whether only an older year has one of the four entries, and the
    newest value of each, which Core uses for a child alone in a simulation.
    """
    nothing = Entry(np.zeros(person.count), np.zeros(person.count, dtype=bool))
    newest = latest = dict.fromkeys(ENTRIES, nothing)

    def replace(old, new, rows):
        return Entry(
            where(rows, new.value, old.value), where(rows, new.entered, old.entered)
        )

    for entries in entries_by_year(person, year):
        this_year = np.any([x.entered for x in entries.values()], axis=0)
        newest = {k: replace(newest[k], x, this_year) for k, x in entries.items()}
        latest = {k: replace(latest[k], x, x.entered) for k, x in entries.items()}
    only_older = np.any(
        [latest[k].entered & ~newest[k].entered for k in ENTRIES], axis=0
    )
    values = {k: x.value for k, x in latest.items()}
    # Core never carries the hours a week.
    values["hours_per_week"] = where(
        entries["hours_per_week"].entered,
        values["hours_per_week"],
        values["hours_per_day"] * values["days_per_week"],
    )
    return newest, only_older, values


def zero_care(entries):
    """Whether the entries say that there are no hours, or no days, of care."""
    amount = {name: x.value for name, x in entries.items()}
    zero = {name: x.entered & (x.value == 0) for name, x in entries.items()}
    no_weekly_hours = amount["hours_per_week"] == 0
    no_hours = zero["hours_per_week"] | (no_weekly_hours & zero["hours_per_day"])
    no_days = (
        no_weekly_hours
        & (amount["days_per_week"] == 0)
        & (amount["days_per_month"] == 0)
        & (zero["days_per_week"] | zero["days_per_month"])
    )
    return no_hours, no_days


def reports_no_care(person, period):
    """Whether zero hours or zero days of care are entered for the child.

    If a branch replaces everyone's hours, a zero there for a child who had no
    entry before, beside one who had, can't be told from a missing entry.
    """
    entries, _, _ = newest_entries(person, period.this_year)
    no_hours, no_days = zero_care(entries)
    # A child with no certified hours can still have an extra shift or day of
    # care, which is paid by the hour or the day (5 CCR 18075(a)(2) and (b)(2)).
    category = entered_time_category(person, period)
    extra_care = (entries["days_per_month"].value > 0) & (
        (category == "DAILY")
        | ((category == "HOURLY") & (entries["hours_per_day"].value > 0))
    )
    return no_days | (no_hours & ~extra_care)


def leaves_schedule_open(entries):
    """Whether the entries lack two of hours a week, hours a day and days."""
    care = {name: x.value > 0 for name, x in entries.items()}
    known_parts = (
        care["hours_per_week"].astype(int)
        + care["hours_per_day"]
        + (care["days_per_week"] | care["days_per_month"])
    )
    no_hours, no_days = zero_care(entries)
    return (known_parts < 2) & ~no_hours & ~no_days


def care_schedule(person, period, parameters):
    """Complete the child's schedule of care from the entries.

    What is entered stands. Two of hours a day, days a week and hours a week
    give the third. Days a month stand for days a week and, if any hours are
    known, the other way round. Daily care without hours is for days that are
    just long enough for the daily rate.
    """
    in_care = ~reports_no_care(person, period)
    entries, only_older, latest = newest_entries(person, period.this_year)
    mixed_years = only_older & leaves_schedule_open(entries)
    weekly_hours, daily_hours, weekly_days, monthly_days = (
        in_care * entries[name].value for name in ENTRIES
    )
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    no_hours, _ = zero_care(entries)
    fewest_hours = (
        (entered_time_category(person, period) == "DAILY")
        & (weekly_hours + daily_hours == 0)
        & (weekly_days + monthly_days > 0)
        & ~no_hours
    )
    daily_hours = where(
        fewest_hours, p.daily_care.daily_child_care_hours_limit, daily_hours
    )
    average_weeks = p.monthly_care.average_weeks
    weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR
    # An earlier year's days a month still hold if they are as many days a week.
    days_this_year = first_known(weekly_days, divide(weekly_hours, daily_hours))
    same_week = (days_this_year > 0) & (
        whole_days_a_week(latest["days_per_month"], average_weeks) == days_this_year
    )
    monthly_days = where(
        same_week & ~entries["days_per_month"].entered,
        latest["days_per_month"],
        monthly_days,
    )
    days_per_week = first_known(
        weekly_days,
        divide(weekly_hours, daily_hours),
        whole_days_a_week(monthly_days, average_weeks),
    )
    # Seven times 30 / 7 hours are 30, and not 29.999999.
    hours_per_week = np.round(
        first_known(weekly_hours, daily_hours * days_per_week), decimals=4
    )
    hours_per_day = first_known(daily_hours, divide(hours_per_week, days_per_week))
    # Monthly care known only by the month averages its hours over 4.33 weeks
    # (5 CCR 18075(e)(2) and (f)(2)).
    only_by_month = (weekly_hours == 0) & (weekly_days == 0)
    schedule = CareSchedule(
        hours_per_day=hours_per_day,
        days_per_week=days_per_week,
        hours_per_week=hours_per_week,
        days_per_month=first_known(
            monthly_days, (hours_per_week > 0) * days_per_week * weeks_per_month
        ),
        hours_per_month=first_known(
            hours_per_day * monthly_days, hours_per_week * weeks_per_month
        ),
        average_weekly_hours=where(
            only_by_month, daily_hours * monthly_days / average_weeks, hours_per_week
        ),
        fewest_hours=fewest_hours,
        mixed_years=mixed_years,
    )
    as_entered = CareSchedule(
        **latest,
        hours_per_month=latest["hours_per_day"] * latest["days_per_month"],
        average_weekly_hours=latest["hours_per_week"],
        fewest_hours=np.zeros(person.count, dtype=bool),
        mixed_years=mixed_years,
    )
    return CareSchedule(
        *(where(mixed_years, x, y) for x, y in zip(as_entered, schedule))
    )


def only_weekly_hours(schedule):
    hours_per_day_unknown = (schedule.hours_per_day == 0) & ~schedule.mixed_years
    return (schedule.hours_per_week > 0) & hours_per_day_unknown


def entered_time_category(person, period):
    return newest_category(person, "ca_calworks_child_care_time_category", period)


def certified_hours(person, period, parameters, category):
    """The child's hours a week, and whether they make the care full-time."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    schedule = care_schedule(person, period, parameters)
    hours = where(
        category == "MONTHLY", schedule.average_weekly_hours, schedule.hours_per_week
    )
    threshold = where(
        category == "WEEKLY",
        p.weekly_care.weekly_child_care_hours_threshold,
        p.monthly_care.weekly_child_care_hours_threshold,
    )
    # Hours and days of different years aren't a certified schedule. So they
    # make the care full-time only under both limits, the one before March 2024 too.
    earlier = parameters("2024-02-01").gov.states.ca.cdss.tanf.child_care
    earlier_threshold = (
        earlier.child_care_time.weekly_care.weekly_child_care_hours_threshold
    )
    threshold = where(
        schedule.mixed_years, max_(threshold, earlier_threshold), threshold
    )
    return hours, hours >= threshold


def billed_time_category(person, period, parameters):
    """The time category entered, or the one that the hours of care call for."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    category = entered_time_category(person, period)
    schedule = care_schedule(person, period, parameters)
    hours_per_day, hours_per_week = schedule.hours_per_day, schedule.hours_per_week
    # The schedule decides between the hourly and the daily rate. Short days
    # are paid by the hour, a few long days a month by the day, and other care
    # by the week (5 CCR 18075(a)-(d), WIC 10374.5(k)). From March 2024 to June
    # 2025, a day of five to under six hours is too long for the hourly rate and
    # too short for the daily one.
    under_weekly_limit = hours_per_week < p.hourly_care.weekly_child_care_hours_limit
    short_days = under_weekly_limit & (
        hours_per_day < p.hourly_care.daily_child_care_hours_limit
    )
    few_long_days = (hours_per_day >= p.daily_care.daily_child_care_hours_limit) & (
        schedule.days_per_month <= p.daily_care.child_care_days_limit
    )
    # With only the hours a week, daily care stays daily if they make a long day.
    can_be_long_day = only_weekly_hours(schedule) & (
        hours_per_week >= p.daily_care.daily_child_care_hours_limit
    )
    by_schedule = np.select(
        [
            (category == "DAILY") & can_be_long_day & under_weekly_limit,
            short_days,
            few_long_days,
        ],
        ["DAILY", "HOURLY", "DAILY"],
        default="WEEKLY",
    )
    follows_schedule = np.isin(category, ["HOURLY", "DAILY"]) & (hours_per_week > 0)
    category = np.where(follows_schedule, by_schedule, category)
    # The tables of 2018 give 0 for part-time license-exempt care by the week or
    # month, because the state set no such ceiling. The ceiling is then the hourly
    # one times the hours of certified need (5 CCR 18074.2(a)(3)).
    hours, full_time = certified_hours(person, period, parameters, category)
    part_time = np.isin(category, ["WEEKLY", "MONTHLY"]) & (hours > 0) & ~full_time
    if part_time.any():
        ceiling = rate_ceiling(person, period, parameters, "PART_TIME_WEEKLY")
        category = np.where(part_time & (ceiling == 0), "HOURLY", category)
    return np.where(
        schedule.mixed_years, entered_time_category(person, period), category
    )


def extra_hours(person, period, parameters):
    """Hours a week that an hourly or daily provider adds to a full-time week."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    by_hour_or_day = np.isin(entered_time_category(person, period), ["HOURLY", "DAILY"])
    full_time_week = by_hour_or_day & (
        billed_time_category(person, period, parameters) == "WEEKLY"
    )
    hours = care_schedule(person, period, parameters).hours_per_week
    return full_time_week * max_(hours - p.hourly_care.extra_hours_threshold, 0)
