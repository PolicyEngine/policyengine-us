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


def schedule_after(schedule, later, average_weeks):
    """The known parts of the child's schedule after a later year's entries.

    What the later ones leave open stays as it was. New days leave the hours a
    day, and new hours a day leave the days. New hours a week leave both, unless
    the two were entered and give other hours. A zero ends its own part only.
    """
    week, day, days, month_days = (schedule[name] for name in ENTRIES)
    entered_days = first_known(days, whole_days_a_week(month_days, average_weeks))

    new = {name: later[name].value > 0 for name in ENTRIES}
    zero = {name: later[name].entered & ~new[name] for name in ENTRIES}
    new_week, new_day = new["hours_per_week"], new["hours_per_day"]
    new_days = new["days_per_week"] | new["days_per_month"]
    # A zero beside hours a week counts as blank.
    no_day = zero["hours_per_day"] & ~new_week
    no_days = (zero["days_per_week"] | zero["days_per_month"]) & ~new_days & ~new_week
    old_week = day * entered_days
    same_week = (old_week == 0) | (
        np.abs(old_week - later["hours_per_week"].value) <= 0.01
    )
    # Two of hours a week, hours a day and days settle the schedule.
    day_stays = ~new_day & ~no_day & (~new_week | (same_week & ~new_days))
    days_stay = ~new_days & ~no_days & (~new_week | (same_week & ~new_day))
    # Before the earlier hours a week go, they give the part that wasn't entered.
    # They stay if nothing but them was known.
    old_days = first_known(days, divide(week, day), entered_days)
    old_day = first_known(day, divide(week, old_days))
    week_stays = (
        ~new_week
        & ~zero["hours_per_week"]
        & ~(new_day & new_days)
        & (~(new_day | no_day) | (old_days == 0))
        & (~(new_days | no_days) | (old_day == 0))
    )
    week_goes = ~week_stays & ~new_week
    # Earlier days a month still hold if the new days a week stand for them.
    a_week = month_days * MONTHS_IN_YEAR / WEEKS_IN_YEAR
    same_days = np.abs(a_week - later["days_per_week"].value) < 0.5
    month_days_stay = days_stay | (
        new["days_per_week"] & ~new["days_per_month"] & ~new_day & ~new_week & same_days
    )
    stays = {
        "hours_per_week": week_stays * week,
        "hours_per_day": day_stays * where(week_goes, old_day, day),
        "days_per_week": days_stay
        * where(week_goes & (month_days == 0), old_days, days),
        "days_per_month": month_days_stay * month_days,
    }
    return {name: where(new[name], later[name].value, stays[name]) for name in ENTRIES}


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


def schedule_entries(person, period, parameters):
    """The four entries that hold for each child, year after year.

    If the newest ones say that there is no care, they stand alone.
    """
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    nothing = np.zeros(person.count)
    schedule = dict.fromkeys(ENTRIES, nothing)
    newest = dict.fromkeys(ENTRIES, Entry(nothing, nothing > 0))
    for later in entries_by_year(person, period.this_year):
        schedule = schedule_after(schedule, later, p.monthly_care.average_weeks)
        any_entered = np.any([x.entered for x in later.values()], axis=0)
        newest = {
            name: Entry(
                where(any_entered, x.value, newest[name].value),
                where(any_entered, x.entered, newest[name].entered),
            )
            for name, x in later.items()
        }
    no_hours, no_days = zero_care(newest)
    stands_alone = no_hours | no_days
    return {
        name: Entry(
            where(stands_alone, x.value, schedule[name]),
            where(stands_alone, x.entered, schedule[name] > 0),
        )
        for name, x in newest.items()
    }


def reports_no_care(person, period, parameters):
    """Whether zero hours or zero days of care are entered for the child.

    If a branch replaces everyone's hours, a zero there for a child who had no
    entry before, beside one who had, can't be told from a missing entry.
    """
    entries = schedule_entries(person, period, parameters)
    no_hours, no_days = zero_care(entries)
    # A child with no certified hours can still have an extra shift or day of
    # care, which is paid by the hour or the day (5 CCR 18075(a)(2) and (b)(2)).
    category = entered_time_category(person, period)
    extra_care = (entries["days_per_month"].value > 0) & (
        (category == "DAILY")
        | ((category == "HOURLY") & (entries["hours_per_day"].value > 0))
    )
    return no_days | (no_hours & ~extra_care)


def care_schedule(person, period, parameters):
    """Complete the child's schedule of care from the entries.

    What is entered stands. Two of hours a day, days a week and hours a week
    give the third. Days a month stand for days a week and, if any hours are
    known, the other way round.
    """
    in_care = ~reports_no_care(person, period, parameters)
    entries = schedule_entries(person, period, parameters)
    weekly_hours, daily_hours, weekly_days, monthly_days = (
        in_care * entries[name].value for name in ENTRIES
    )
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    average_weeks = p.monthly_care.average_weeks
    weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR
    days_per_week = first_known(
        weekly_days,
        divide(weekly_hours, daily_hours),
        whole_days_a_week(monthly_days, average_weeks),
    )
    hours_per_week = first_known(weekly_hours, daily_hours * days_per_week)
    hours_per_day = first_known(daily_hours, divide(hours_per_week, days_per_week))
    # Monthly care known only by the month averages its hours over 4.33 weeks
    # (5 CCR 18075(e)(2) and (f)(2)).
    only_by_month = (weekly_hours == 0) & (weekly_days == 0)
    return CareSchedule(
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


def long_day(category, p):
    """The hours that make a day long enough for the daily rate.

    The regulation asks for six (5 CCR 18075(b)), and the state's rate pages for
    five, where the hourly rate has ended since March 2024. So care entered as
    daily gets the daily rate as soon as a day is too long for the hourly one.
    """
    six_hours = p.daily_care.daily_child_care_hours_limit
    return where(
        category == "DAILY",
        min_(p.hourly_care.daily_child_care_hours_limit, six_hours),
        six_hours,
    )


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
    few_long_days = (hours_per_day >= long_day(category, p)) & (
        schedule.days_per_month <= p.daily_care.child_care_days_limit
    )
    # With only the hours a week, daily care stays daily if they make a long day.
    can_be_long_day = only_weekly_hours(schedule) & (
        hours_per_week >= long_day(category, p)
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


def extra_hours(person, period, parameters):
    """Hours a week that an hourly provider adds to a full-time week."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.child_care_time
    full_time_week = (entered_time_category(person, period) == "HOURLY") & (
        billed_time_category(person, period, parameters) == "WEEKLY"
    )
    hours = care_schedule(person, period, parameters).hours_per_week
    return full_time_week * max_(hours - p.hourly_care.extra_hours_threshold, 0)
