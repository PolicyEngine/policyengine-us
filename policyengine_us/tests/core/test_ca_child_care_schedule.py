"""One California child care schedule gives one payment, however it is entered.

Hours a day, days a week, hours a week and days a month can each be entered or
left out. Two of the hours a day, the hours a week and the days settle the
schedule, and then the payment for a billing unit is the same. Days entered for
the month count as they are. Without them a month has 52 / 12 weeks.
"""

from itertools import combinations

import pytest

from policyengine_us import Simulation

ENTRIES = {
    "childcare_hours_per_day": lambda days, hours, month_days: hours,
    "childcare_hours_per_week": lambda days, hours, month_days: days * hours,
    "childcare_days_per_week": lambda days, hours, month_days: days,
    "childcare_attending_days_per_month": lambda days, hours, month_days: month_days,
}
DAYS = {"childcare_days_per_week", "childcare_attending_days_per_month"}


def settles(names):
    """Two of hours a day, hours a week and days settle the schedule."""
    return len(set(names) - DAYS) + bool(set(names) & DAYS) >= 2


WAYS = [
    names
    for count in (2, 3, 4)
    for names in combinations(ENTRIES, count)
    if settles(names)
]
UNITS = ("HOURLY", "DAILY", "WEEKLY", "MONTHLY")

# Ceilings for a child of three in Los Angeles County. A center since 2022: 14.11
# an hour, 73.99 a day, 309.93 or 227.58 a week and 1,253.26 or 793.85 a month,
# full-time or part-time. License-exempt care in 2019: 3.34, 36.37, 150.18 a week
# and 606.60 a month, with no part-time ceiling by the week or month.
# Each schedule is (days a week, hours a day), with the amounts for UNITS.
WEEK_PART, WEEK_FULL = 227.58 * 52 / 12, 309.93 * 52 / 12
CASES = {
    # By the hour: under 25 hours a week and five a day. By the day: from five hours
    # on, since July 2025.
    ("2026-02", "CHILD_CARE_CENTER"): {
        (3, 3): (550.29, 550.29, WEEK_PART, 793.85),
        (1, 4.9): (299.60, 299.60, WEEK_PART, 793.85),
        (1, 5): (320.62, 320.62, WEEK_PART, 793.85),
        (2, 5.9): (641.25, 641.25, WEEK_PART, 793.85),
        (2, 6): (641.25, 641.25, WEEK_PART, 793.85),
        (1, 9): (320.62, 320.62, WEEK_PART, 793.85),
        (4, 5.5): (WEEK_PART, WEEK_PART, WEEK_PART, 793.85),
        (4, 6): (WEEK_PART, WEEK_PART, WEEK_PART, 793.85),
        (5, 5): (WEEK_FULL, WEEK_FULL, WEEK_FULL, 1_253.26),
    },
    # From March 2024 to June 2025, a day of five to under six hours is too long for
    # the hourly rate and too short for the daily one.
    ("2025-06", "CHILD_CARE_CENTER"): {
        (1, 4.9): (299.60, 299.60, WEEK_PART, 793.85),
        (1, 5): (WEEK_PART, WEEK_PART, WEEK_PART, 793.85),
        (2, 5.9): (WEEK_PART, WEEK_PART, WEEK_PART, 793.85),
        (2, 6): (641.25, 641.25, WEEK_PART, 793.85),
    },
    ("2025-07", "CHILD_CARE_CENTER"): {
        (1, 5): (320.62, 320.62, WEEK_PART, 793.85),
    },
    # By the hour: under 30 hours a week and six a day.
    ("2023-02", "CHILD_CARE_CENTER"): {
        (3, 3): (550.29, 550.29, WEEK_PART, 793.85),
        (2, 5.9): (721.49, 721.49, WEEK_PART, 793.85),
        (2, 6): (641.25, 641.25, WEEK_PART, 793.85),
        (1, 9): (320.62, 320.62, WEEK_PART, 793.85),
        (4, 6): (WEEK_PART, WEEK_PART, WEEK_PART, 793.85),
        (5, 5): (1_528.58, 1_528.58, WEEK_PART, 793.85),
    },
    # 12.19 an hour, 67.37 a day, 1,124.28 or 727.62 a month. Weeks as above.
    ("2019-02", "CHILD_CARE_CENTER"): {
        (3, 3): (475.41, 475.41, WEEK_PART, 727.62),
        (2, 5.9): (623.32, 623.32, WEEK_PART, 727.62),
        (2, 6): (583.87, 583.87, WEEK_PART, 727.62),
        (1, 9): (291.94, 291.94, WEEK_PART, 727.62),
        (4, 6): (WEEK_PART, WEEK_PART, WEEK_PART, 727.62),
        (5, 5): (1_320.58, 1_320.58, WEEK_PART, 727.62),
    },
    # 8.59 an hour, 38.98 a day, 171.69 or 124.79 a week, 704.34 or 483.36 a month.
    ("2026-02", "LICENSE_EXEMPT"): {
        (3, 3): (335.01, 335.01, 540.76, 483.36),
        (2, 5.9): (337.83, 337.83, 540.76, 483.36),
        (2, 6): (337.83, 337.83, 540.76, 483.36),
        (1, 9): (168.91, 168.91, 540.76, 483.36),
        (4, 6): (540.76, 540.76, 540.76, 483.36),
        (5, 5): (743.99, 743.99, 743.99, 704.34),
    },
    ("2023-02", "LICENSE_EXEMPT"): {
        (3, 3): (335.01, 335.01, 540.76, 483.36),
        (2, 5.9): (439.24, 439.24, 540.76, 483.36),
        (2, 6): (337.83, 337.83, 540.76, 483.36),
        (1, 9): (168.91, 168.91, 540.76, 483.36),
        (4, 6): (540.76, 540.76, 540.76, 483.36),
        (5, 5): (930.58, 930.58, 540.76, 483.36),
    },
    # Part-time care is paid for its hours: 39, 51.13, 52, 39, 104 and 108.33.
    ("2019-02", "LICENSE_EXEMPT"): {
        (3, 3): (130.26, 130.26, 130.26, 130.26),
        (2, 5.9): (170.79, 170.79, 170.79, 170.79),
        (2, 6): (315.21, 315.21, 173.68, 173.68),
        (1, 9): (157.60, 157.60, 130.26, 130.26),
        (4, 6): (347.36, 347.36, 347.36, 347.36),
        (5, 5): (361.83, 361.83, 361.83, 361.83),
    },
}


def payments(month, provider, children):
    """Each child's monthly payment, for a bill above every ceiling."""
    year = int(month[:4])
    people, units, spm_units, households = {}, {}, {}, {}
    for i, (unit, entries) in enumerate(children):
        members = [f"parent_{i}", f"child_{i}"]
        people[members[0]] = {"age": {year: 30}}
        people[members[1]] = {
            "age": {year: 3},
            "ca_calworks_child_care_provider_category": {year: provider},
            "ca_calworks_child_care_time_category": {year: unit},
            "pre_subsidy_childcare_expenses": {year: 120_000},
            **{
                name: value if isinstance(value, dict) else {year: value}
                for name, value in entries.items()
            },
        }
        units[f"unit_{i}"] = {"members": members}
        spm_units[f"unit_{i}"] = {
            "members": members,
            "ca_calworks_child_care_eligible": {year: True},
        }
        households[f"unit_{i}"] = {
            "members": members,
            "state_code": {year: "CA"},
            "county": {year: "LOS_ANGELES_COUNTY_CA"},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": units,
            "families": units,
            "marital_units": units,
            "spm_units": spm_units,
            "households": households,
        }
    )
    return simulation.calculate("ca_calworks_child_care_payment", month)[1::2]


def check_every_way(month, provider, cases, ways):
    children, expected, names = [], [], []
    for schedule, amounts in cases.items():
        entries = {name: value(*schedule) for name, value in ENTRIES.items()}
        for unit, amount in zip(UNITS, amounts):
            for way in ways:
                known = {name: entries[name] for name in way}
                # A zero for one of the others counts as blank.
                zeros = {name: 0 for name in ENTRIES if name not in way}
                zeros.pop("childcare_hours_per_week", None)
                for variant in (known, {**known, **zeros}):
                    children.append((unit, variant))
                    expected.append(amount)
                    names.append((schedule, unit, variant))
    for name, amount, payment in zip(
        names, expected, payments(month, provider, children)
    ):
        assert payment == pytest.approx(amount, abs=0.01), name


@pytest.mark.parametrize("month, provider", CASES)
def test_every_way_of_entering_a_schedule_gives_the_same_payment(month, provider):
    cases = {
        (days, hours, days * 52 / 12): amounts
        for (days, hours), amounts in CASES[month, provider].items()
    }
    check_every_way(month, provider, cases, WAYS)


def test_the_days_of_the_month_count_as_entered():
    cases = {
        # 12 days of 5.25 hours are 63 hours, and ten days of four are 40, at 14.11.
        (3, 5.25, 12): (888.93, 888.93, WEEK_PART, 793.85),
        (2, 4, 10): (564.40, 564.40, WEEK_PART, 793.85),
        # Ten long days at 73.99.
        (2, 8, 10): (739.90, 739.90, WEEK_PART, 793.85),
    }
    ways = [way for way in WAYS if "childcare_attending_days_per_month" in way]
    check_every_way("2023-02", "CHILD_CARE_CENTER", cases, ways)


def test_only_the_hours_a_week_give_the_lowest_amount():
    # The rules don't say what hours without days get, so the model takes the
    # least that they can give: 4 * 52 / 12 * 14.11 by the hour. Ten and 24 hours
    # can be one long day, 52 / 12 * 73.99, and 24.5 hours two. From 25 hours the
    # full-time week is paid, although two long days would cost less by the day.
    hours_and_amounts = {
        4: 244.57,
        10: 320.62,
        24: 320.62,
        24.5: 641.25,
        25: WEEK_FULL,
    }
    children = [
        (unit, {"childcare_hours_per_week": hours})
        for unit in ("HOURLY", "WEEKLY")
        for hours in hours_and_amounts
    ]
    by_the_hour = list(hours_and_amounts.values())
    by_the_week = [WEEK_PART] * 4 + [WEEK_FULL]
    assert payments("2026-02", "CHILD_CARE_CENTER", children) == pytest.approx(
        by_the_hour + by_the_week, abs=0.01
    )


def test_the_lowest_amount_takes_each_rates_own_adjustment():
    # The evening factor of 1.25 is for daily care and not for hourly care. Six
    # hours cost less by the hour, 6 * 52 / 12 * 14.11, than one evening of care,
    # 1.25 * 52 / 12 * 73.99. Ten don't. A severe disability adjusts both by 1.5.
    cases = [
        ("EVENING_AND_WEEKEND_I", 6, 366.86),
        ("EVENING_AND_WEEKEND_I", 10, 400.78),
        ("SEVERELY_DISABLED", 10, 480.93),
        # More than 24 hours need two days.
        ("EVENING_AND_WEEKEND_I", 24.5, 801.56),
    ]
    children = [
        (
            unit,
            {
                "childcare_hours_per_week": hours,
                "ca_calworks_child_care_factor_category": factor,
            },
        )
        for unit in ("HOURLY", "DAILY")
        for factor, hours, _ in cases
    ]
    assert payments("2026-02", "CHILD_CARE_CENTER", children) == pytest.approx(
        [amount for *_, amount in cases] * 2, abs=0.01
    )


def test_an_entry_that_leaves_the_schedule_open():
    children = [
        ("HOURLY", {"childcare_days_per_week": 2}),
        ("HOURLY", {"childcare_hours_per_day": 8}),
        ("DAILY", {"childcare_hours_per_day": 8}),
        ("DAILY", {"childcare_days_per_week": 2}),
        # Days without hours count as days long enough for daily care. More than 14
        # a month are paid by the week.
        ("DAILY", {"childcare_attending_days_per_month": 2 * 52 / 12}),
        ("DAILY", {"childcare_attending_days_per_month": 20}),
    ]
    assert payments("2026-02", "CHILD_CARE_CENTER", children) == pytest.approx(
        [0, 0, 0, 641.25, 641.25, WEEK_FULL], abs=0.01
    )


BY_DAY, BY_WEEK = "childcare_hours_per_day", "childcare_hours_per_week"
WEEK_DAYS = "childcare_days_per_week"
MONTH_DAYS = "childcare_attending_days_per_month"


def check(month, cases):
    children = [(unit, entries) for unit, entries, _ in cases]
    expected = [amount for *_, amount in cases]
    assert payments(month, "CHILD_CARE_CENTER", children) == pytest.approx(
        expected, abs=0.01
    )


def test_a_year_without_entries_takes_over_the_newest_ones():
    cases = [
        # 12 hours a week in two days, and 15 hours a week.
        ("HOURLY", {BY_WEEK: {2025: 12}, WEEK_DAYS: {2025: 2}}, 641.25),
        ("MONTHLY", {BY_WEEK: {2025: 15}}, 793.85),
        # Care that started after a year without any, and care that ended.
        (
            "WEEKLY",
            {BY_WEEK: {2023: 0}, BY_DAY: {2024: 8}, WEEK_DAYS: {2024: 5}},
            WEEK_FULL,
        ),
        (
            "WEEKLY",
            {BY_DAY: {2023: 8}, WEEK_DAYS: {2023: 5}, BY_WEEK: {2024: 0}},
            0,
        ),
    ]
    check("2026-02", cases)


def test_entries_that_settle_a_year_replace_older_ones():
    cases = [
        # Three days of three hours after full days: 9 * 52 / 12 * 14.11.
        (
            "HOURLY",
            {BY_DAY: {2025: 8}, WEEK_DAYS: {2025: 5, 2026: 3}, BY_WEEK: {2026: 9}},
            550.29,
        ),
        # Zero days end the care.
        (
            "DAILY",
            {BY_DAY: {2025: 8}, MONTH_DAYS: {2025: 20}, WEEK_DAYS: {2026: 0}},
            0,
        ),
    ]
    check("2026-02", cases)


def test_entries_of_several_years_that_agree_give_the_lawful_amount():
    cases = [
        # The same days, entered by the week in 2026 and by the month before: 13 days
        # of 73.99, and eight, which are two a week.
        ("DAILY", {MONTH_DAYS: {2025: 13}, WEEK_DAYS: {2026: 3}}, 961.87),
        (
            "DAILY",
            {MONTH_DAYS: {2025: 8}, WEEK_DAYS: {2026: 2}, BY_DAY: {2026: 5}},
            591.92,
        ),
        # Eight days a month aren't three a week: 13 days.
        (
            "DAILY",
            {MONTH_DAYS: {2025: 8}, WEEK_DAYS: {2026: 3}, BY_DAY: {2026: 5}},
            961.87,
        ),
        # A year without care leaves the five days of the year before.
        (
            "WEEKLY",
            {WEEK_DAYS: {2024: 5}, BY_DAY: {2024: 8, 2025: 0, 2026: 8}},
            WEEK_FULL,
        ),
        # The same two days again, for 12 hours a week, and days for 15 hours a week.
        ("WEEKLY", {BY_WEEK: {2025: 12}, WEEK_DAYS: {2025: 2, 2026: 2}}, WEEK_PART),
        ("WEEKLY", {BY_WEEK: {2025: 15}, WEEK_DAYS: {2026: 5}}, WEEK_PART),
    ]
    check("2026-02", cases)


def test_entries_that_leave_a_year_open_arent_completed_from_older_ones():
    """They are paid as entered: hourly care for the hours a day times the days a
    month, daily care for the days a month, and weekly care for every week. Weekly
    and monthly care is part-time unless hours a day and days a week make 30 hours.
    """
    cases_of_2023 = [
        # 12 and eight days at 73.99, whatever the hours of 2022 were.
        ("DAILY", {BY_WEEK: {2022: 6}, MONTH_DAYS: {2023: 12}}, 887.88),
        (
            "DAILY",
            {BY_WEEK: {2022: 12}, WEEK_DAYS: {2022: 3}, MONTH_DAYS: {2023: 8}},
            591.92,
        ),
    ]
    check("2023-02", cases_of_2023)
    five_days_after_four = {BY_WEEK: {2025: 20}, WEEK_DAYS: {2025: 4, 2026: 5}}
    cases_of_2026 = [
        ("WEEKLY", five_days_after_four, WEEK_PART),
        ("MONTHLY", five_days_after_four, 793.85),
        ("HOURLY", five_days_after_four, 0),
        # Eight hours on five days are 40 hours, and five on five are only 25.
        ("WEEKLY", {BY_DAY: {2025: 8}, WEEK_DAYS: {2025: 3, 2026: 5}}, WEEK_FULL),
        ("WEEKLY", {BY_DAY: {2025: 5}, WEEK_DAYS: {2025: 2, 2026: 5}}, WEEK_PART),
        # 20 days at 73.99, also above the full-time monthly ceiling.
        ("DAILY", {BY_DAY: {2025: 8}, MONTH_DAYS: {2025: 20, 2026: 20}}, 1_479.80),
        # 20 days of two hours at 14.11, and hours a day without days a month.
        ("HOURLY", {MONTH_DAYS: {2025: 20}, BY_DAY: {2026: 2}}, 564.40),
        ("HOURLY", {BY_WEEK: {2025: 40}, BY_DAY: {2026: 2}}, 0),
        # New hours or days that don't tell the rest. Entering both for 2026 would
        # give 244.57, 961.87, 917.15, 550.29 and the full-time week.
        ("HOURLY", {BY_DAY: {2025: 8}, WEEK_DAYS: {2025: 5}, BY_WEEK: {2026: 4}}, 0),
        ("HOURLY", {BY_WEEK: {2025: 12}, WEEK_DAYS: {2025: 2, 2026: 3}}, 0),
        ("HOURLY", {BY_WEEK: {2025: 40}, BY_DAY: {2025: 8, 2026: 3}}, 0),
        ("HOURLY", {BY_WEEK: {2025: 12, 2026: 9}, WEEK_DAYS: {2025: 3}}, 0),
        ("WEEKLY", {BY_DAY: {2025: 0}, WEEK_DAYS: {2026: 5}}, WEEK_PART),
    ]
    check("2026-02", cases_of_2026)


def test_the_same_single_entry_each_year_counts_as_in_one_year():
    cases = [
        ("WEEKLY", {WEEK_DAYS: {2025: 5, 2026: 5}}, WEEK_FULL),
        ("WEEKLY", {BY_WEEK: {2025: 29, 2026: 29}}, WEEK_FULL),
        ("HOURLY", {BY_WEEK: {2025: 10, 2026: 10}}, 320.62),
        ("DAILY", {MONTH_DAYS: {2025: 20, 2026: 20}}, WEEK_FULL),
    ]
    check("2026-02", cases)


def test_seven_days_of_a_seventh_of_30_hours_are_full_time():
    check("2023-02", [("WEEKLY", {BY_DAY: 30 / 7, WEEK_DAYS: 7}, WEEK_FULL)])
