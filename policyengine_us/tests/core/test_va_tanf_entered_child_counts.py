"""Which zeros of own_children_in_household say that a Virginia veteran isn't a parent.

The YAML cases enter each count for one person. These cover a situation built in
Python, a chart that repeats its people, and counts set for everyone at once, as from
a dataset. In both homes a veteran of 45 claims a child of 8 who has been a permanent
resident for 2 of the 5 years. Virginia pays two people $489 a month if the veteran's
service exempts the child, and $0 if it doesn't.
"""

import numpy as np
import pytest

from policyengine_us import Simulation


def simulation(first_count=None, second_count=None, **more):
    veterans = [{"age": 45, "is_veteran": True} for _ in range(2)]
    for veteran, count in zip(veterans, (first_count, second_count)):
        if count is not None:
            veteran["own_children_in_household"] = count
    child = {
        "age": 8,
        "immigration_status": "LEGAL_PERMANENT_RESIDENT",
        "years_since_us_entry": 2,
    }
    people = {
        "veteran_1": veterans[0],
        "child_1": child,
        "veteran_2": veterans[1],
        "child_2": child,
    }
    people = {
        name: {
            variable: value if isinstance(value, dict) else {"2026": value}
            for variable, value in inputs.items()
        }
        for name, inputs in people.items()
    }
    homes = {
        f"home_{number}": {"members": [f"veteran_{number}", f"child_{number}"]}
        for number in (1, 2)
    }
    place = {
        "state_code": {"2026": "VA"},
        "county_str": {"2026": "ARLINGTON_COUNTY_VA"},
    }
    situation = {
        "people": people,
        "tax_units": homes,
        "families": homes,
        "spm_units": homes,
        "households": {name: {**home, **place} for name, home in homes.items()},
        **more,
    }
    return Simulation(situation=situation)


def grants(sim):
    return np.asarray(sim.calculate("va_tanf", "2026-01"), dtype=float).tolist()


@pytest.mark.parametrize(
    "first_count, second_count, expected",
    [
        (None, None, [489, 489]),
        (0, None, [0, 489]),
        (None, 0, [489, 0]),
        (0, 1, [0, 489]),
        (None, 1, [489, 489]),
        (0, 0, [0, 0]),
    ],
)
def test_entered_zero_counts_for_that_person_alone(first_count, second_count, expected):
    assert grants(simulation(first_count, second_count)) == expected


@pytest.mark.parametrize(
    "first_count, second_count, expected",
    [
        # Core carries the 2025 count into 2026.
        ({"2025": 0}, None, [0, 489]),
        # The latest entry counts.
        ({"2025": 0, "2026": 1}, {"2025": 1, "2026": 0}, [489, 0]),
        # Another family's entry for 2026 fills the second veteran's 2026 with zero.
        # Her own entry says one child, so the claim stands.
        ({"2026": 0}, {"2025": 1}, [0, 489]),
        # A later year's entry isn't known yet.
        ({"2027": 0}, None, [489, 489]),
    ],
)
def test_latest_entry_counts(first_count, second_count, expected):
    assert grants(simulation(first_count, second_count)) == expected


def test_chart_repeats_the_entered_counts():
    # At the second point the second veteran gets $1,068 / 12 = $89 a month in
    # unemployment benefits, and $489 - $89 = $400.
    axis = {
        "name": "unemployment_compensation",
        "period": "2026",
        "index": 2,
        "min": 0,
        "max": 1_068,
        "count": 2,
    }
    assert grants(simulation(0, None, axes=[[axis]])) == [0, 489, 0, 400]


@pytest.mark.parametrize(
    "counts, expected", [([0, 0, 0, 0], [0, 0]), ([0, 0, 1, 0], [0, 489])]
)
@pytest.mark.parametrize("year", ["2025", "2026"])
def test_counts_set_for_everyone_are_all_answers(year, counts, expected):
    sim = simulation()
    sim.set_input("own_children_in_household", year, np.array(counts))
    assert grants(sim) == expected


# An aunt's service cannot waive the five-year wait after only two years.
# A parent can qualify for $489 - $0 = $489 monthly, or $5,868 annually.
@pytest.mark.parametrize(
    "counts, expected", [([0, 0, 0, 0], [0, 0]), ([0, 0, 1, 0], [0, 489])]
)
def test_full_array_replaces_omission_and_answer(counts, expected):
    sim = simulation(None, 0)
    sim.set_input("own_children_in_household", "2026", np.array(counts))
    assert grants(sim) == expected


@pytest.mark.parametrize(
    "index, expected", [(0, [0, 0, 489, 0]), (2, [489, 0, 489, 489])]
)
def test_count_axis_changes_only_selected_veteran(index, expected):
    axis = {
        "name": "own_children_in_household",
        "period": "2026",
        "index": index,
        "min": 0,
        "max": 1,
        "count": 2,
    }
    assert grants(simulation(None, 0, axes=[[axis]])) == expected


@pytest.mark.parametrize("second_count, other_grant", [(0, 0), (None, 489)])
def test_count_axis_answers_only_for_the_named_veteran(second_count, other_grant):
    axis = {
        "name": "own_children_in_household",
        "period": "2026",
        "index": 0,
        "min": 0,
        "max": 1,
        "count": 2,
    }
    sim = simulation(None, second_count, axes=[[axis]])
    assert grants(sim) == [0, other_grant, 489, other_grant]


def test_counts_set_after_an_individual_answer():
    sim = simulation(None, 0)
    sim.set_input("own_children_in_household", "2026", np.zeros(4))
    assert grants(sim) == [0, 0]


def test_branch_inherits_counts_except_for_a_later_individual_entry():
    sim = simulation(None, {"2026": 1})
    sim.set_input("own_children_in_household", "2025", np.zeros(4))
    assert grants(sim.get_branch("trial")) == [0, 489]
