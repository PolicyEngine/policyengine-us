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
