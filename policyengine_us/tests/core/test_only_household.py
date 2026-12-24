"""People a situation leaves out of its only household live in it."""

import pytest
from policyengine_core.errors import SituationParsingError

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.tools.only_household import put_everyone_in_only_household

PEOPLE = {"parent": {"age": {"2026": 40}}, "child": {"age": {"2026": 9}}}


@pytest.mark.parametrize("members", [None, [], ["parent"], "parent"])
@pytest.mark.parametrize("variable", ["state_code", "state_code_str"])
def test_everyone_lives_in_the_only_household(members, variable):
    household = {variable: {"2026": "GA"}}
    if members is not None:
        household["members"] = members
    simulation = Simulation(
        situation={"people": PEOPLE, "households": {"household": household}}
    )
    assert simulation.calculate("state_code_str", 2026).tolist() == ["GA"]
    assert simulation.calculate("household_size", 2026).tolist() == [2]


def test_people_are_added_in_the_order_listed():
    situation = {
        "people": {"one": {}, "two": {}, "three": {}},
        "households": {"home": {"members": ["two"], "state_code": "NY"}},
    }
    result = put_everyone_in_only_household(situation)
    home = {"members": ["two", "one", "three"], "state_code": "NY"}
    assert result == {"people": situation["people"], "households": {"home": home}}
    # The caller's own situation is unchanged.
    assert situation["households"]["home"]["members"] == ["two"]


@pytest.mark.parametrize(
    "households",
    [
        None,
        {},
        {"home": {"members": ["one", "two"]}},
        {"home": {"members": ["one", 2]}},
        {"home": {"members": ["one"]}, "flat": {}},
        {"home": []},
        {"home": {"members": {"one": 1}}},
    ],
    ids=[
        "none given",
        "empty",
        "everyone listed",
        "a number for a name",
        "two households",
        "malformed household",
        "malformed members",
    ],
)
def test_other_situations_are_unchanged(households):
    people = {"one": {}, "2" if "2" in str(households) else "two": {}}
    situation = {"people": people, "households": households}
    assert put_everyone_in_only_household(situation) is situation


def test_core_still_reports_a_member_who_is_not_a_person():
    situation = {"people": {"one": {}}, "households": {"home": {"members": 0}}}
    result = put_everyone_in_only_household(situation)
    assert result["households"]["home"]["members"] == [0, "one"]
    with pytest.raises(SituationParsingError, match="Unexpected value: 0"):
        Simulation(situation=situation)


@pytest.mark.parametrize("members", [None, {"one": 1}])
def test_core_rejects_invalid_members(members):
    situation = {"people": {"one": {}}, "households": {"home": {"members": members}}}
    with pytest.raises(SituationParsingError, match="members.*Invalid type"):
        Simulation(situation=situation)


def test_state_strings_follow_each_households_state_by_year():
    assert system.variables["state_code_str"].default_value == ""
    simulation = Simulation(
        situation={
            "people": {"one": {}, "two": {}},
            "households": {
                "first": {
                    "members": ["one"],
                    "state_code": {"2024": "MA", "2025": "NY"},
                    "state_code_str": {"2024": "MA"},
                },
                "second": {
                    "members": ["two"],
                    "state_code": {"2024": "NY"},
                    "state_code_str": {"2025": "MA"},
                },
            },
        }
    )
    for year, states in [(2024, ["MA", "NY"]), (2025, ["NY", "MA"])]:
        assert simulation.calculate("state_code_str", year).tolist() == states
        assert (
            simulation.calculate("state_code", year).decode_to_str().tolist() == states
        )
        assert (
            simulation.calculate("state_name", year).decode_to_str().tolist() == states
        )


def test_person_outside_multiple_households_gets_the_default_state():
    simulation = Simulation(
        situation={
            "people": {"one": {}, "two": {}, "three": {}},
            "households": {
                "first": {"members": ["one"], "state_code_str": {"2024": "MA"}},
                "second": {"members": ["two"], "state_code": {"year:2024:1": "NY"}},
            },
        }
    )
    assert simulation.calculate("state_code_str", 2024).tolist() == ["MA", "NY", "CA"]


def test_cross_year_state_fips_sweep_preserves_fixed_household_state():
    simulation = Simulation(
        situation={
            "people": {"one": {}, "two": {}},
            "households": {
                "first": {"members": ["one"], "state_code": {"2024": "MA"}},
                "second": {"members": ["two"], "state_code": {"2024": "NY"}},
            },
            "axes": [
                [
                    {
                        "name": "state_fips",
                        "index": 1,
                        "period": "2025",
                        "min": 6,
                        "max": 36,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    # Household 1 must remain MA in 2024 across both 2025 sweep points.
    assert simulation.calculate("state_code_str", 2024).tolist() == [
        "MA",
        "NY",
        "MA",
        "NY",
    ]


def test_empty_state_code_str_on_other_household_does_not_wipe_resolved_state():
    simulation = Simulation(
        situation={
            "people": {"one": {}, "two": {}},
            "households": {
                "first": {"members": ["one"], "state_code_str": {"2024": "MA"}},
                "second": {"members": ["two"], "state_code_str": {"2024": ""}},
            },
        }
    )
    assert simulation.calculate("state_code_str", 2024).tolist() == ["MA", "CA"]
