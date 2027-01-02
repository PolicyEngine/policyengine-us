"""Kentucky SNAP: one household's entries don't speak for its neighbor."""

# Python, because these cases need Simulation(situation=...), as on the website, and one
# of them needs a chart.
import pytest

from policyengine_us import Simulation

YEAR = "2026"


def test_neighbors_heating_entries_do_not_answer_for_a_propane_bill():
    # Each renter of 70 has Social Security of 1,120 a month and rent of 219.50.
    # The first pays 651 a month for propane and says that it heats, but enters
    # neither flag. Its bill doesn't count: 9 x 24 + 3 x 35 = 321.
    # The second pays 651 a month for electricity and enters both flags as false. Its
    # bill counts: 9 x 149 + 3 x 160 = 1,821.
    utilities = {
        "first": {
            "bottled_gas_expense": {YEAR: 7_812},
            "heating_type": {YEAR: "PROPANE"},
        },
        "second": {
            "pre_subsidy_electricity_expense": {YEAR: 7_812},
            "has_heating_expense": {YEAR: False},
            "has_cooling_expense": {YEAR: False},
        },
    }
    situation = {
        "people": {
            name: {
                "age": {YEAR: 70},
                "social_security_retirement": {YEAR: 13_440},
                "weekly_hours_worked_before_lsr": {YEAR: 0},
                "rent": {YEAR: 2_634},
            }
            for name in utilities
        },
        "spm_units": {
            name: {
                "members": [name],
                "has_snap_qualifying_energy_assistance": {YEAR: False},
                **bills,
            }
            for name, bills in utilities.items()
        },
        "households": {
            name: {"members": [name], "state_code": {YEAR: "KY"}} for name in utilities
        },
    }
    for entity in ("tax_units", "families", "marital_units"):
        situation[entity] = {name: {"members": [name]} for name in utilities}
    simulation = Simulation(situation=situation)
    assert simulation.calculate("snap", 2026).round(2).tolist() == [321, 1_821]


ENTRY = "has_snap_qualifying_energy_assistance"
MONTHS = [f"{YEAR}-{month:02d}" for month in range(1, 13)]


def renters(units, rent, axes=None, listed=None):
    """Renters of 70 with Social Security of 1,250 a month in 2026."""
    situation = {
        "people": {
            name: {
                "age": {YEAR: 70},
                "social_security_retirement": {YEAR: 15_000},
                "weekly_hours_worked_before_lsr": {YEAR: 0},
                "rent": {YEAR: rent},
            }
            for name in units
        },
        "spm_units": {
            name: {"members": [name], **entries}
            for name, entries in units.items()
            if listed is None or name in listed
        },
        "households": {
            name: {"members": [name], "state_code": {YEAR: "KY"}} for name in units
        },
    }
    for entity in ("tax_units", "families", "marital_units"):
        situation[entity] = {name: {"members": [name]} for name in units}
    if axes:
        situation["axes"] = axes
    return Simulation(situation=situation)


def snap(units, rent, axes=None):
    return renters(units, rent, axes).calculate("snap", 2026).round(2).tolist()


# Rent is 650.50. has_snap_qualifying_energy_assistance.yaml works out the years:
# 561 with the 65 of water and sewage bills, 1,737 with the heating allowance, 1,533
# with the basic allowance (a missing entry) and 324 without any utility cost.
@pytest.mark.parametrize(
    "first, second, expected",
    [
        # January alone doesn't answer for the year, whatever the neighbor enters.
        ({MONTHS[0]: False}, {YEAR: False}, [1_533, 561]),
        ({MONTHS[0]: True}, {YEAR: True}, [1_533, 1_737]),
        ({YEAR: True}, {month: True for month in MONTHS[:11]}, [1_737, 1_533]),
        # A year and twelve months are the same answer.
        ({YEAR: False}, {month: False for month in MONTHS}, [561, 561]),
        ({month: True for month in MONTHS}, {YEAR: False}, [1_737, 561]),
        # The default, entered for the year, is no answer.
        ({YEAR: -1}, {YEAR: False}, [1_533, 561]),
    ],
)
def test_each_household_answers_for_itself(first, second, expected):
    bills = {"water_expense": {YEAR: 504}, "sewage_expense": {YEAR: 276}}
    units = {"first": {**bills, ENTRY: first}, "second": {**bills, ENTRY: second}}
    assert snap(units, rent=7_806) == expected


def test_person_outside_the_listed_units_has_no_entry():
    units = {
        "first": {
            "water_expense": {YEAR: 504},
            "sewage_expense": {YEAR: 276},
            ENTRY: {YEAR: False},
        },
        "second": {},
    }
    simulation = renters(units, rent=7_806, listed=["first"])
    # Only the first renter's 42 for water and 23 for sewage count as actual bills.
    bills = simulation.calculate("snap_actual_utility_expense", "2026-01")
    assert bills.round(2).tolist() == [65, 0]


def test_chart_keeps_each_households_entries():
    # Rent is 300.50 and electricity 600. The first renter's Social Security is 1,250,
    # then 1,350 a month, and both heating entries are false, so the bill counts.
    #   1,250: 9 x 99 + 3 x 111 = 1,224 (snap_actual_utility_expense.yaml).
    #   1,350: January 1,141 - (900.50 - 570.50) = 811, and 298 - 244 = 54. October
    #   1,133 - (900.50 - 566.50) = 799, and 306 - 240 = 66. 9 x 54 + 3 x 66 = 684.
    # The second renter leaves both out and keeps 9 x 24 + 3 x 25 = 291.
    bill = {"pre_subsidy_electricity_expense": {YEAR: 7_200}, ENTRY: {YEAR: False}}
    flags = {
        "has_heating_expense": {YEAR: False},
        "has_cooling_expense": {YEAR: False},
    }
    axis = {
        "name": "social_security_retirement",
        "period": YEAR,
        "index": 0,
        "min": 15_000,
        "max": 16_200,
        "count": 2,
    }
    units = {"first": {**bill, **flags}, "second": bill}
    assert snap(units, rent=3_606, axes=[[axis]]) == [1_224, 291, 684, 291]


def utility_entries(answers):
    return {
        ENTRY: answers,
        "heat_expense_included_in_rent": {YEAR: True},
        "has_heating_expense": {YEAR: False},
        "has_cooling_expense": {YEAR: False},
        "water_expense": {YEAR: 480},
        "sewage_expense": {YEAR: 480},
    }


# With $80 of bills, net income is 831 then 819, giving 48 then 60.
# With the heating allowance it is 523 then 497, giving 141 then 156.
# Swapping one month changes 612 or 1,737 by 93 before October, 96 after.
@pytest.mark.parametrize(
    "month, year_answer, expected",
    [
        ("2026-01", True, 1_644),
        ("2026-01", False, 705),
        ("2026-07", True, 1_644),
        ("2026-07", False, 705),
        ("2026-11", True, 1_641),
        ("2026-11", False, 708),
    ],
)
@pytest.mark.parametrize("neighbor", ["none", "year", "months"])
def test_month_overrides_year_for_one_renter(month, year_answer, expected, neighbor):
    units = {"first": utility_entries({YEAR: year_answer, month: not year_answer})}
    amounts = [expected]
    if neighbor != "none":
        periods = [YEAR] if neighbor == "year" else MONTHS
        units["second"] = utility_entries(dict.fromkeys(periods, year_answer))
        amounts.append(1_737 if year_answer else 612)
    assert snap(units, rent=7_806) == amounts


def test_january_overrides_year_without_bills():
    # At 1,200 a month and rent of 520.50, heating gives 124 then 140.
    # Without it the minimum applies: 24 then 25.
    # 124 + 8 x 24 + 3 x 25 = 391; 24 + 8 x 124 + 3 x 140 = 1,436.
    units = {
        name: {
            ENTRY: answers,
            "heat_expense_included_in_rent": {YEAR: True},
            "has_heating_expense": {YEAR: False},
            "has_cooling_expense": {YEAR: False},
        }
        for name, answers in {
            "january": {YEAR: False, MONTHS[0]: True},
            "rest": {YEAR: True, MONTHS[0]: False},
            "year": {YEAR: False},
            "months": dict.fromkeys(MONTHS, True),
        }.items()
    }
    simulation = renters(units, rent=6_246)
    simulation.set_input("social_security_retirement", YEAR, [14_400] * len(units))
    assert simulation.calculate("snap", 2026).tolist() == [391, 1_436, 291, 1_536]


def test_income_chart_preserves_overrides_and_missing_months():
    # At 1,350 a month January net is 673, giving 298 - 202 = 96.
    # Other months pay the minimum: 96 + 8 x 24 + 3 x 25 = 363.
    # Both incomplete neighbors keep the basic allowance.
    units = {
        "first": utility_entries({YEAR: False, MONTHS[0]: True}),
        "partial": utility_entries({MONTHS[0]: True}),
        "missing": utility_entries({YEAR: -1, MONTHS[0]: False}),
    }
    axis = {
        "name": "social_security_retirement",
        "period": YEAR,
        "index": 0,
        "min": 15_000,
        "max": 16_200,
        "count": 2,
    }
    assert snap(units, rent=7_806, axes=[[axis]]) == [
        705,
        1_533,
        1_533,
        363,
        1_533,
        1_533,
    ]


def test_family_without_utility_entries_keeps_previous_calculation():
    situation = {
        "people": {
            "adult": {
                "age": {YEAR: 35},
                "employment_income": {YEAR: 24_000},
                "rent": {YEAR: 12_000},
            },
            "child": {"age": {YEAR: 6}},
        },
        "households": {
            "home": {"members": ["adult", "child"], "state_code": {YEAR: "KY"}}
        },
    }
    assert Simulation(situation=situation).calculate("snap", 2026).tolist() == [2_688]


def assistance_axis(period, index=0):
    return {
        "name": ENTRY,
        "period": period,
        "index": index,
        "min": 0,
        "max": 1,
        "count": 2,
    }


@pytest.mark.parametrize(
    "period, year_answer, expected",
    [
        # January stays at 141. The other months pay 8 x 48 + 3 x 60
        # or 8 x 141 + 3 x 156. With January at 48 both totals fall by 93.
        (YEAR, False, [705, 1_737]),
        (YEAR, True, [612, 1_644]),
        # Only January changes, from 48 to 141.
        (MONTHS[0], False, [612, 705]),
    ],
)
def test_chart_changes_only_the_selected_period(period, year_answer, expected):
    units = {"first": utility_entries({YEAR: year_answer, MONTHS[0]: not year_answer})}
    assert snap(units, rent=7_806, axes=[[assistance_axis(period)]]) == expected


def test_assistance_chart_preserves_incomplete_neighbor():
    units = {
        "partial": utility_entries({MONTHS[0]: True}),
        "second": utility_entries({YEAR: False, MONTHS[0]: True}),
    }
    # January alone leaves the basic allowance, 9 x 124 + 3 x 139.
    axes = [[assistance_axis(YEAR, index=1)]]
    assert snap(units, rent=7_806, axes=axes) == [1_533, 705, 1_533, 1_737]


def one_point(value, index=0):
    axis = assistance_axis(YEAR, index)
    axis.update(min=value, count=1)
    del axis["max"]
    return axis


# With no bills, January pays 24. From February the heating allowance gives
# 24 + 8 x 141 + 3 x 156 = 1,620. Without it, 9 x 24 + 3 x 36 = 324.
@pytest.mark.parametrize(
    "axis, expected",
    [(one_point(1), 1_620), ({**one_point(1), "max": 1}, 1_620), (one_point(0), 324)],
)
def test_one_point_keeps_january(axis, expected):
    units = {"first": {ENTRY: {YEAR: False, MONTHS[0]: False}}}
    assert snap(units, rent=7_806, axes=[[axis]]) == [expected]


def test_parallel_one_point_axes_keep_separate_answers():
    units = {
        name: {ENTRY: {YEAR: False, MONTHS[0]: False}} for name in ("first", "second")
    }
    axes = [[one_point(1), one_point(0, index=1)]]
    assert snap(units, rent=7_806, axes=axes) == [1_620, 324]


def test_one_point_with_independent_income_axis_preserves_neighbor():
    units = {"first": {ENTRY: {YEAR: False, MONTHS[0]: False}}, "neighbor": {}}
    income = {
        "name": "social_security_retirement",
        "period": YEAR,
        "index": 0,
        "min": 15_000,
        "max": 16_200,
        "count": 2,
    }
    # At 16,200 a year, January pays the minimum of 24. From February,
    # 1,141 - (650.50 + 388 - 570.50) = 673, giving 298 - 202 = 96.
    # From October, 1,133 - (650.50 + 402 - 566.50) = 647, giving 306 - 195 = 111.
    # The year pays 24 + 8 x 96 + 3 x 111 = 1,125.
    axes = [[one_point(1)], [income]]
    assert snap(units, rent=7_806, axes=axes) == [1_620, 324, 1_125, 324]


def test_one_point_without_maximum_in_ohio():
    units = {"first": {ENTRY: {YEAR: False, MONTHS[0]: False}}}
    simulation = renters(units, rent=7_806, axes=[[one_point(0)]])
    simulation.set_input("state_code", YEAR, ["OH"])
    assert simulation.calculate("snap", 2026).round(2).tolist() == [324]


# The renter with $1,250 a month and no bills gets 9 x 24 + 3 x 36 = 324 without the
# heating allowance and 9 x 141 + 3 x 156 = 1,737 with it all year.
def test_one_point_ignores_an_empty_maximum():
    units = {"first": {ENTRY: {YEAR: False}}, "neighbor": {}}
    income = {
        "name": "social_security_retirement",
        "period": YEAR,
        "index": 0,
        "min": 15_000,
        "max": 16_200,
        "count": 2,
    }
    # At 16,200 a year the allowance gives 96, then 111 (see above): 9 x 96 + 3 x 111.
    axes = [[{**one_point(1), "max": None}], [income]]
    assert snap(units, rent=7_806, axes=axes) == [1_737, 324, 1_197, 324]


@pytest.mark.parametrize(
    "entries",
    # No entry beside the chart, or the year entered as a span of twelve months.
    [{}, {ENTRY: {"month:2026-01:12": False}}],
)
def test_yearly_chart_answers_for_the_whole_year(entries):
    axes = [[assistance_axis(YEAR)]]
    assert snap({"first": entries}, rent=7_806, axes=axes) == [324, 1_737]


@pytest.mark.parametrize("charted", [0, 1])
def test_chart_keeps_a_neighbors_later_answers(charted):
    # Nobody has an entry in the situation. The answers of both renters are set later.
    axes = [[one_point(0, index=charted)]]
    simulation = renters({"first": {}, "second": {}}, rent=7_806, axes=axes)
    answers, expected = [1, 1], [1_737, 1_737]
    answers[charted], expected[charted] = 0, 324
    for month in MONTHS:
        simulation.set_input(ENTRY, month, answers)
    assert simulation.calculate("snap", 2026).round(2).tolist() == expected


def test_chart_of_january_keeps_the_year_of_a_single_unit():
    # Core also takes one unit under its singular name.
    situation = {
        "people": {
            "renter": {
                "age": {YEAR: 70},
                "social_security_retirement": {YEAR: 15_000},
                "weekly_hours_worked_before_lsr": {YEAR: 0},
                "rent": {YEAR: 7_806},
            }
        },
        "spm_unit": {"members": ["renter"], ENTRY: {YEAR: True}},
        "household": {"members": ["renter"], "state_code": {YEAR: "KY"}},
        "axes": [[{**one_point(1), "period": MONTHS[0]}]],
    }
    simulation = Simulation(situation=situation)
    assert simulation.calculate("snap", 2026).round(2).tolist() == [1_737]


def test_missing_chart_point_keeps_the_households_own_answers():
    units = {
        "assisted": {ENTRY: {YEAR: True, MONTHS[0]: False}},
        "bills": utility_entries({YEAR: False, MONTHS[0]: False}),
    }
    # Assistance from February: 24 + 8 x 141 + 3 x 156 = 1,620.
    # Bills of 80 without assistance: 9 x 48 + 3 x 60 = 612.
    axes = [[one_point(-1), one_point(-1, index=1)]]
    assert snap(units, rent=7_806, axes=axes) == [1_620, 612]
    # Points of -1, 0 and 1 for the second renter, whose January stays false:
    # 48 + 8 x 141 + 3 x 156 = 1,644 at the last one.
    axes = [[{**assistance_axis(YEAR, index=1), "min": -1, "count": 3}]]
    amounts = snap(units, rent=7_806, axes=axes)
    assert amounts == [1_620, 612, 1_620, 612, 1_620, 1_644]


@pytest.mark.parametrize("entries", [{}, {ENTRY: {YEAR: False}}])
def test_chart_with_a_date_sets_its_month(entries):
    # The date sets December, the other axis the year: 9 x 24 + 2 x 36 + 156 = 444.
    axes = [[one_point(0), {**one_point(1), "period": "2026-12-01"}]]
    assert snap({"first": entries}, rent=7_806, axes=axes) == [444]
