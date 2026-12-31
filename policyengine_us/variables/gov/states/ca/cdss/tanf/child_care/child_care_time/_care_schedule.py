from typing import NamedTuple

from policyengine_us.model_api import *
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


class Entry(NamedTuple):
    """An entry for each child, whether there is one, and if it's an earlier year's."""

    value: np.ndarray
    entered: np.ndarray
    carried: np.ndarray


def latest_entry(person, name, year):
    """Each child's entry for the year or, without one, the newest earlier one.

    Core carries an entry to later years, until anyone in the simulation enters
    a newer one. The others are then blank, so read their earlier entry here.
    Core never carries the hours a week, because they have a formula.
    """
    simulation = person.simulation
    value = person(name, year)
    entered = input_rows(person, name, year, value)
    if name == "childcare_hours_per_week":
        # The formula's days times hours aren't an entry.
        value = where(entered, value, 0)
    carried = np.zeros(person.count, dtype=bool)
    entered_periods = simulation.get_holder(name).get_input_periods(
        simulation.branch_name
    )
    earlier = [known for known in entered_periods if known.start < year.start]
    for known in sorted(earlier, key=lambda known: known.start, reverse=True):
        earlier_value = person(name, known)
        fills_in = ~entered & ~carried & input_rows(person, name, known, earlier_value)
        value = where(fills_in, earlier_value, value)
        carried = carried | fills_in
    return Entry(value, entered | carried | (value != 0), carried)


def schedule_entries(person, period):
    """The four entries for each child's schedule.

    An entry of an earlier year only fills in what the year's own leave open.
    """
    year = period.this_year
    entries = {
        name: latest_entry(person, variable, year)
        for name, variable in (
            ("hours_per_week", "childcare_hours_per_week"),
            ("hours_per_day", "childcare_hours_per_day"),
            ("days_per_week", "childcare_days_per_week"),
            ("days_per_month", "childcare_attending_days_per_month"),
        )
    }
    new = {name: x.entered & ~x.carried for name, x in entries.items()}
    care = {name: new[name] & (x.value > 0) for name, x in entries.items()}
    new_days = new["days_per_week"] | new["days_per_month"]
    # Earlier days a month still hold if the new days a week stand for them.
    weekly_from_month = entries["days_per_month"].value * MONTHS_IN_YEAR / WEEKS_IN_YEAR
    same_days = care["days_per_week"] & (
        np.abs(weekly_from_month - entries["days_per_week"].value) < 0.5
    )
    new_zero_hours = ~care["hours_per_week"] & (
        new["hours_per_week"] | (new["hours_per_day"] & ~care["hours_per_day"])
    )
    # Two of hours a week, hours a day and days settle the schedule.
    known_parts = (
        care["hours_per_week"].astype(int)
        + care["hours_per_day"]
        + (care["days_per_week"] | care["days_per_month"])
    )
    for name, x in entries.items():
        replaced = (known_parts >= 2) | new_zero_hours
        if name.startswith("days"):
            replaced = replaced | (new_days & ~same_days)
        elif name == "hours_per_week":
            replaced = replaced | new_days | new["hours_per_day"]
        # An earlier zero ends with any newer care.
        replaced = x.carried & (replaced | ((known_parts > 0) & (x.value == 0)))
        entries[name] = Entry(
            where(replaced, 0, x.value), x.entered & ~replaced, x.carried & ~replaced
        )
    return entries


def reports_no_care(person, period):
    """Whether zero hours or zero days of care are entered for the child.

    If a branch replaces everyone's hours, a zero there for a child who had no
    entry before, beside one who had, can't be told from a missing entry.
    """
    entries = schedule_entries(person, period)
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
    # A child with no certified hours can still have an extra shift or day of
    # care, which is paid by the hour or the day (5 CCR 18075(a)(2) and (b)(2)).
    category = entered_time_category(person, period)
    extra_care = (amount["days_per_month"] > 0) & (
        (category == "DAILY") | ((category == "HOURLY") & (amount["hours_per_day"] > 0))
    )
    return no_days | (no_hours & ~extra_care)


def care_schedule(person, period, parameters):
    """Complete the child's schedule of care from the entries.

    What is entered stands. Two of hours a day, days a week and hours a week
    give the third. Days a month stand for days a week and, if any hours are
    known, the other way round.
    """

    def first_known(*values):
        return select([value > 0 for value in values], values, default=0)

    def divide(amount, by):
        return where(by > 0, amount / where(by > 0, by, 1), 0)

    in_care = ~reports_no_care(person, period)
    entries = schedule_entries(person, period)
    weekly_hours, daily_hours, weekly_days, monthly_days = (
        in_care * entries[name].value
        for name in (
            "hours_per_week",
            "hours_per_day",
            "days_per_week",
            "days_per_month",
        )
    )
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR
    # A certified week has a whole number of days: 13 a month are three a week.
    average_days = monthly_days / p.monthly_care.average_weeks
    whole_days = max_(np.floor(average_days + 0.5), monthly_days > 0)
    # New hours a week that differ from an earlier year's days and hours a day
    # leave open which of the two has changed.
    earlier_hours = daily_hours * first_known(weekly_days, whole_days)
    changed = (
        (weekly_hours > 0)
        & entries["hours_per_day"].carried
        & (earlier_hours > 0)
        & (np.abs(earlier_hours - weekly_hours) > 0.01)
        & (entries["days_per_week"].carried | entries["days_per_month"].carried)
    )
    daily_hours, weekly_days, monthly_days, average_days, whole_days = (
        where(changed, 0, x)
        for x in (daily_hours, weekly_days, monthly_days, average_days, whole_days)
    )
    days_per_week = first_known(
        weekly_days, divide(weekly_hours, daily_hours), whole_days
    )
    hours_per_week = first_known(weekly_hours, daily_hours * days_per_week)
    # Monthly care known only by the month averages its hours over 4.33 weeks
    # (5 CCR 18075(e)(2) and (f)(2)).
    only_by_month = (weekly_hours == 0) & (weekly_days == 0)
    return CareSchedule(
        hours_per_day=first_known(daily_hours, divide(hours_per_week, days_per_week)),
        days_per_week=days_per_week,
        hours_per_week=hours_per_week,
        days_per_month=first_known(
            monthly_days, (hours_per_week > 0) * days_per_week * weeks_per_month
        ),
        hours_per_month=first_known(
            daily_hours * monthly_days, hours_per_week * weeks_per_month
        ),
        average_weekly_hours=where(
            only_by_month, daily_hours * average_days, hours_per_week
        ),
    )


def only_weekly_hours(schedule):
    return (schedule.hours_per_week > 0) & (schedule.hours_per_day == 0)


def entered_time_category(person, period):
    category = person("ca_calworks_child_care_time_category", period)
    return np.asarray(category.decode_to_str()).astype(str)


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
    return hours, hours >= threshold


def billed_time_category(person, period, parameters):
    """The time category entered, or the one that the hours of care call for."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    category = entered_time_category(person, period)
    schedule = care_schedule(person, period, parameters)
    hours_per_day, hours_per_week = schedule.hours_per_day, schedule.hours_per_week
    # The schedule decides between the hourly and the daily rate. Short days
    # are paid by the hour, a few long days a month by the day, and other care
    # by the week (5 CCR 18075(a)-(d), WIC 10374.5(k)).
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
    return category


def lowest_ceiling(person, period, parameters):
    """The least a month that hourly or daily care can get for its hours a week.

    With only the hours a week entered, the length of a day is unknown. They can
    be short days at the hourly rate, or one long day at the daily rate. Other
    children have no such limit.
    """
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    schedule = care_schedule(person, period, parameters)
    category = billed_time_category(person, period, parameters)
    applies = (
        only_weekly_hours(schedule)
        & np.isin(entered_time_category(person, period), ["HOURLY", "DAILY"])
        & np.isin(category, ["HOURLY", "DAILY"])
    )
    if not applies.any():
        return np.full(person.count, np.inf)
    hours = schedule.hours_per_week
    hourly = rate_ceiling(person, period, parameters, "PART_TIME_HOURLY")
    daily = rate_ceiling(person, period, parameters, "FULL_TIME_DAILY")
    can_be_long_day = hours >= p.daily_care.daily_child_care_hours_limit
    weekly = where(can_be_long_day, min_(hourly * hours, daily), hourly * hours)
    return where(applies, weekly * WEEKS_IN_YEAR / MONTHS_IN_YEAR, np.inf)


def extra_hours(person, period, parameters):
    """Hours a week that an hourly provider adds to a full-time week."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    full_time_week = (entered_time_category(person, period) == "HOURLY") & (
        billed_time_category(person, period, parameters) == "WEEKLY"
    )
    hours = care_schedule(person, period, parameters).hours_per_week
    return full_time_week * max_(hours - p.hourly_care.extra_hours_threshold, 0)
