"""One household's California child care result doesn't depend on another's entries.

When one household enters a variable, Core gives the others its default and
skips its formula. Each case adds a household with one entry.
"""

import pytest

from policyengine_us import Simulation

GROUPS = ("tax_units", "spm_units", "families", "marital_units")
MONTHS = ("2021-02", "2026-02")


def every_year(value):
    return {2021: value, 2026: value}


def in_month(month, value):
    return {f"{year}-{month}": value for year in (2021, 2026)}


CATEGORY = "ca_calworks_child_care_time_category"
PROVIDER = "ca_calworks_child_care_provider_category"
FACTOR = "ca_calworks_child_care_factor_category"
FULL_WEEK = {"age": 3, "childcare_days_per_week": 5, "childcare_hours_per_day": 8}
# Each home's children and county.
HOMES = {
    "weekly": ([FULL_WEEK], {"county": "FRESNO_COUNTY_CA"}),
    "days_a_month": (
        [
            {
                "age": 1,
                CATEGORY: "MONTHLY",
                "childcare_attending_days_per_month": 20,
                "childcare_hours_per_day": 6,
            }
        ],
        {"county_fips": "06019"},
    ),
    "relative_by_the_hour": (
        [
            {
                **FULL_WEEK,
                CATEGORY: "HOURLY",
                PROVIDER: "LICENSE_EXEMPT",
                "childcare_attending_days_per_month": 20,
            }
        ],
        {},
    ),
    "no_hours": ([{"age": 5.5, "childcare_days_per_week": 5}], {}),
    "after_school": (
        [{"age": 8, CATEGORY: "MONTHLY", "childcare_hours_per_week": 15}],
        {"county_str": "KINGS_COUNTY_CA"},
    ),
    "long_week": (
        [
            {
                "age": 3,
                CATEGORY: "HOURLY",
                "childcare_days_per_week": 5,
                "childcare_hours_per_day": 12,
                "childcare_attending_days_per_month": 21,
            }
        ],
        {},
    ),
    "four_days_by_the_hour": (
        [
            {
                "age": 7,
                CATEGORY: "HOURLY",
                "childcare_hours_per_week": 24,
                "childcare_days_per_week": 4,
            }
        ],
        {"county": "SANTA_CLARA_COUNTY_CA"},
    ),
    "hours_and_days_of_2021": (
        [
            {
                "age": 8,
                CATEGORY: "MONTHLY",
                "childcare_days_per_week": {2021: 5},
                "childcare_hours_per_day": {2021: 3},
            }
        ],
        {},
    ),
    "hours_a_week_of_2021": (
        [{"age": 8, CATEGORY: "MONTHLY", "childcare_hours_per_week": {2021: 15}}],
        {},
    ),
    "days_a_month_of_2021": (
        [
            {
                "age": 3,
                CATEGORY: "HOURLY",
                "childcare_hours_per_week": 12,
                "childcare_attending_days_per_month": {2021: 4},
            }
        ],
        {},
    ),
    "days_a_month_of_both_years": (
        [
            {
                "age": 3,
                CATEGORY: "HOURLY",
                "childcare_hours_per_week": 12,
                "childcare_attending_days_per_month": 4,
            }
        ],
        {},
    ),
    "daily_since_january": (
        [
            {
                "age": 3,
                CATEGORY: in_month("01", "DAILY"),
                "childcare_attending_days_per_month": 8,
            }
        ],
        {},
    ),
    "daily_in_january_weekly_since": (
        [
            {
                **FULL_WEEK,
                CATEGORY: {**in_month("01", "DAILY"), **in_month("02", "WEEKLY")},
            }
        ],
        {},
    ),
    "family_home_since_january": (
        [{**FULL_WEEK, PROVIDER: in_month("01", "FAMILY_CHILD_CARE_HOME")}],
        {},
    ),
    "evenings_since_january": (
        [{**FULL_WEEK, FACTOR: in_month("01", "EVENING_AND_WEEKEND_I")}],
        {},
    ),
    "care_after_a_year_without": (
        [
            {
                "age": 3,
                "childcare_hours_per_week": {2019: 0},
                "childcare_hours_per_day": {2021: 8},
                "childcare_days_per_week": {2021: 5},
            }
        ],
        {},
    ),
    "days_a_month_after_hours_a_week": (
        [
            {
                "age": 3,
                CATEGORY: "DAILY",
                "childcare_hours_per_week": {2021: 12},
                "childcare_days_per_week": {2021: 3},
                "childcare_attending_days_per_month": {2026: 8},
            }
        ],
        {},
    ),
    "other_days_after_hours_a_week": (
        [
            {
                "age": 3,
                "childcare_hours_per_week": {2021: 20},
                "childcare_days_per_week": {2021: 4, 2026: 5},
            }
        ],
        {},
    ),
    "one_long_day": (
        [
            {
                "age": 3,
                CATEGORY: "HOURLY",
                "childcare_hours_per_week": 9,
                "childcare_days_per_week": 1,
            }
        ],
        {},
    ),
    "daily": (
        [
            {
                "age": 3,
                CATEGORY: "DAILY",
                "childcare_hours_per_day": 8,
                "childcare_attending_days_per_month": 20,
            }
        ],
        {},
    ),
    "one_child_in_care": (
        [
            {"age": 3, CATEGORY: "MONTHLY", "childcare_hours_per_day": 0},
            {"age": 4, CATEGORY: "MONTHLY", "childcare_hours_per_week": 40},
        ],
        {},
    ),
}
CHILD_ENTRIES = [
    ("childcare_hours_per_week", 40),
    ("childcare_hours_per_week", 0),
    ("childcare_hours_per_day", 0),
    ("childcare_days_per_week", 0),
    ("childcare_attending_days_per_month", 20),
    ("childcare_attending_days_per_month", 0),
    (CATEGORY, "DAILY"),
    (CATEGORY, in_month("02", "HOURLY")),
    (CATEGORY, in_month("02", "WEEKLY")),
    (PROVIDER, "FAMILY_CHILD_CARE_HOME"),
    (PROVIDER, in_month("02", "LICENSE_EXEMPT")),
    (FACTOR, in_month("02", "EXCEPTIONAL_NEEDS")),
    ("ca_calworks_child_care_full_time", True),
    ("ca_calworks_child_care_full_time", False),
    ("ca_calworks_child_care_requests_part_time", True),
    ("ca_calworks_child_care_in_school_age_classroom", True),
    (FACTOR, "EVENING_AND_WEEKEND_I"),
    ("childcare_provider_county", "ALAMEDA_COUNTY_CA"),
    ("pre_subsidy_childcare_expenses", 6_000),
    ("pre_subsidy_childcare_expenses", 0),
    ("monthly_age", {month: 5.9 for month in MONTHS}),
    ("age_in_month", {month: 0.5 for month in MONTHS}),
    ("age_in_month", {month: 0 for month in MONTHS}),
    ("age", 12),
]
HOUSEHOLD_ENTRIES = [
    ("county", "ALAMEDA_COUNTY_CA"),
    ("county_str", "ALAMEDA_COUNTY_CA"),
    ("county_fips", "06001"),
]


def simulate(homes):
    people, units, households = {}, {}, {}
    for name, (children, household) in homes.items():
        members = [f"{name}_parent"]
        people[members[0]] = {"age": every_year(30)}
        for i, child in enumerate(children):
            members.append(f"{name}_child_{i}")
            people[members[-1]] = {
                key: v if isinstance(v, dict) else every_year(v)
                for key, v in child.items()
            }
        units[name] = {"members": members}
        households[name] = {
            "members": members,
            "state_code": every_year("CA"),
            **{key: every_year(v) for key, v in household.items()},
        }
    spm_units = {
        name: {
            **unit,
            "ca_calworks_child_care_eligible": every_year(True),
            "spm_unit_pre_subsidy_childcare_expenses": every_year(24_000),
        }
        for name, unit in units.items()
    }
    situation = {group: units for group in GROUPS}
    situation.update(people=people, spm_units=spm_units, households=households)
    simulation = Simulation(situation=situation)
    return {
        name: [
            float(simulation.calculate("ca_calworks_child_care", month)[i])
            for month in MONTHS
        ]
        for i, name in enumerate(homes)
    }


@pytest.fixture(scope="module")
def alone():
    return {name: simulate({name: home})[name] for name, home in HOMES.items()}


def test_every_home_gets_a_payment(alone):
    assert all(max(amounts) > 0 for amounts in alone.values())


def test_entries_of_an_earlier_year_still_hold(alone):
    # The part-time monthly ceiling, and a full-time week.
    assert alone["hours_and_days_of_2021"][1] == pytest.approx(501.85, abs=0.01)
    assert alone["hours_a_week_of_2021"][1] == pytest.approx(501.85, abs=0.01)
    assert alone["care_after_a_year_without"][1] == pytest.approx(1_343.03, abs=0.01)


def test_a_category_holds_from_the_month_of_its_entry(alone):
    # Eight days at 67.37 and 73.99, and full-time weeks of 301.55 and 309.93 in a
    # center and of 214.55 and 245.28 in a family child care home. Evenings: 1.25.
    for home, amounts in {
        "daily_since_january": [538.96, 591.92],
        "daily_in_january_weekly_since": [1_306.72, 1_343.03],
        "family_home_since_january": [929.72, 1_062.88],
        "evenings_since_january": [1_633.40, 1_678.79],
    }.items():
        assert alone[home] == pytest.approx(amounts, abs=0.01), home


def test_entries_of_two_years_arent_put_together(alone):
    # Four days at 67.37 in 2021. The days aren't entered for 2026.
    assert alone["days_a_month_of_2021"] == pytest.approx([269.48, 0], abs=0.01)
    assert alone["days_a_month_of_both_years"] == pytest.approx(
        [269.48, 295.96], abs=0.01
    )
    # Eight days at 73.99, and a part-time week.
    assert alone["days_a_month_after_hours_a_week"][1] == pytest.approx(
        591.92, abs=0.01
    )
    assert alone["other_days_after_hours_a_week"][1] == pytest.approx(986.18, abs=0.01)


def test_the_same_single_entry_each_year_counts_as_in_one_year(alone):
    # Five days a week without hours are full-time in Stage One: 52 / 12 times
    # 301.55 in 2021 and 309.93 in 2026.
    assert alone["no_hours"] == pytest.approx([1_306.72, 1_343.03], abs=0.01)


@pytest.mark.parametrize(
    "where, name, value",
    [("child", *entry) for entry in CHILD_ENTRIES]
    + [("household", *entry) for entry in HOUSEHOLD_ENTRIES],
)
def test_another_households_entry_changes_nothing(alone, where, name, value):
    child = dict(FULL_WEEK)
    household = {}
    (child if where == "child" else household)[name] = value
    together = simulate({**HOMES, "neighbor": ([child], household)})
    for home, amounts in alone.items():
        assert together[home] == pytest.approx(amounts, abs=0.01), home


@pytest.mark.parametrize("neighbor_first", [True, False])
def test_the_order_of_the_homes_changes_nothing(alone, neighbor_first):
    """All of a neighbor's categories are newer, whoever is entered first."""
    child = {
        **FULL_WEEK,
        CATEGORY: in_month("02", "HOURLY"),
        PROVIDER: in_month("02", "LICENSE_EXEMPT"),
        FACTOR: in_month("02", "EXCEPTIONAL_NEEDS"),
    }
    neighbor = {"neighbor": ([child], {})}
    homes = {**neighbor, **HOMES} if neighbor_first else {**HOMES, **neighbor}
    together = simulate(homes)
    for home, amounts in alone.items():
        assert together[home] == pytest.approx(amounts, abs=0.01), home
