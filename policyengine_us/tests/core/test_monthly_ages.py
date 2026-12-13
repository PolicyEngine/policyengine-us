"""A monthly age given for one person leaves everyone else at their yearly age."""

import pytest

from policyengine_us import Simulation
from policyengine_us.tools.monthly_ages import fill_missing_monthly_ages

MONTH = "2026-10"


def household(people, axes=None):
    members = list(people)
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {"spm_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "households": {"household": {"members": members, "state_code": {"2026": "MD"}}},
    }
    if axes:
        situation["axes"] = axes
    return situation


def filled(people, axes=None, default_period="2026"):
    situation = {"people": people} | ({"axes": axes} if axes else {})
    return fill_missing_monthly_ages(situation, default_period, 40)


def test_an_adult_without_a_monthly_age_is_not_a_newborn():
    simulation = Simulation(
        situation=household(
            {
                "older": {"age": {"2026": 60}},
                "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
            }
        )
    )
    assert simulation.calculate("monthly_age", MONTH).tolist() == [60, 30]
    # Nobody is a child, so neither adult is exempt from the SNAP time limit
    # for living with one.
    child_present = simulation.calculate("has_snap_abawd_household_child", MONTH)
    assert child_present.tolist() == [False, False]
    # A month nobody entered already used the yearly ages.
    assert simulation.calculate("monthly_age", "2026-09").tolist() == [60, 30]


def test_a_newborns_monthly_age_of_zero_stays():
    simulation = Simulation(
        situation=household({"parent": {}, "newborn": {"monthly_age": {MONTH: 0}}})
    )
    # The parent gives no age, so gets the model's default of 40.
    assert simulation.calculate("monthly_age", MONTH).tolist() == [40, 0]


def test_a_swept_yearly_age_sweeps_the_monthly_age():
    axis = {"name": "age", "period": "2026", "min": 20, "max": 60, "count": 3}
    simulation = Simulation(
        situation=household(
            {"swept": {}, "other": {"monthly_age": {MONTH: 30}}}, [[axis]]
        )
    )
    assert simulation.calculate("monthly_age", MONTH).tolist() == [
        *(20, 30),
        *(40, 30),
        *(60, 30),
    ]


@pytest.mark.parametrize(
    "age, month, expected",
    [
        (60, "2026-10", 60),
        ({"2026": 60}, "2026-10", 60),
        # The year's own age counts, then the latest earlier one.
        ({"2025": 59, "2026": 60}, "2025-10", 59),
        ({"2025": 59}, "2026-10", 59),
        # A later age does not carry back.
        ({"2027": 61}, "2026-10", 40),
        ({"2026": None}, "2026-10", 40),
        (None, "2026-10", 40),
        # Core divides a yearly amount by 12 for each month.
        (60, "2026", 720),
    ],
)
def test_the_age_used(age, month, expected):
    people = {"one": {"age": age}, "two": {"monthly_age": {month: 30}}}
    assert filled(people)["people"] == {
        "one": {"age": age, "monthly_age": {month: expected}},
        "two": {"monthly_age": {month: 30}},
    }


def test_each_person_keeps_the_months_they_enter():
    people = {
        "one": {"age": 60, "monthly_age": {"2026-01": 59}},
        "two": {"age": 30, "monthly_age": {"2026-02": 30}},
    }
    result = filled(people)["people"]
    assert result["one"]["monthly_age"] == {"2026-01": 59, "2026-02": 60}
    assert result["two"]["monthly_age"] == {"2026-02": 30, "2026-01": 30}


def test_a_swept_monthly_age_leaves_others_at_their_yearly_age():
    axis = {"name": "monthly_age", "period": MONTH, "min": 0, "max": 2, "count": 3}
    result = filled({"swept": {"age": 1}, "other": {"age": 35}}, [[axis]])
    assert result["people"]["other"]["monthly_age"] == {MONTH: 35}
    assert result["axes"] == [[axis]]


@pytest.mark.parametrize(
    "situation",
    [
        {"people": {"one": {"age": 60}, "two": {}}},
        {"people": {"one": {"monthly_age": {MONTH: 60}}}},
        {"people": ["one"]},
        {"employment_income": 1},
    ],
    ids=["no monthly ages", "everyone has one", "malformed", "no people"],
)
def test_nothing_to_fill(situation):
    assert fill_missing_monthly_ages(situation, "2026", 40) is situation


def test_the_callers_situation_is_unchanged():
    people = {"one": {"age": 60}, "two": {"monthly_age": {MONTH: 30}}}
    filled(people)
    assert people == {"one": {"age": 60}, "two": {"monthly_age": {MONTH: 30}}}
