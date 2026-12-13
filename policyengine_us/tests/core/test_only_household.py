"""People a situation leaves out of its only household live in it."""

import pytest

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


def test_both_state_inputs_have_the_same_default():
    default = system.variables["state_code"].default_value
    assert system.variables["state_code_str"].default_value == default.name
