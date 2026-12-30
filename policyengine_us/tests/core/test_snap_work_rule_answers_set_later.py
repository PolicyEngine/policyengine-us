"""Only the Python API can supply answers after building the household."""

import numpy as np
import pytest

from policyengine_us import Simulation

YEAR = "2026"
MONTHS = [f"{YEAR}-{month:02d}" for month in range(1, 13)]
REFUSAL = "is_tanf_work_requirement_noncompliant"
TIME_LIMIT = "meets_snap_abawd_work_requirements"


def build_home(states, used=3, entered=None):
    situation = {
        entity: {}
        for entity in (
            "people",
            "tax_units",
            "families",
            "marital_units",
            "spm_units",
            "households",
        )
    }
    for state in states:
        single = states == ["AR"]
        adult = f"{state}_adult"
        members = [adult]
        person = {"age": {YEAR: 35 if single else 38 if state == "DC" else 43}}
        situation["people"][adult] = person
        if not single:
            person["snap_abawd_countable_months_used"] = {YEAR: used}
            child = f"{state}_child"
            members.append(child)
            situation["people"][child] = {"age": {YEAR: 15}}
        for name in members:
            situation["marital_units"][name] = {"members": [name]}
        for entity in ("tax_units", "families", "spm_units"):
            situation[entity][state] = {"members": members}
        situation["households"][state] = {
            "members": members,
            "state_code": {YEAR: state},
        }
        unit = situation["spm_units"][state]
        if len(states) == 2:
            unit["receives_tanf"] = {YEAR: False}
        if state == "DC":
            unit["is_tanf_enrolled"] = dict.fromkeys(MONTHS, True)
            if entered is True:
                person[REFUSAL] = dict.fromkeys(MONTHS, True)
            elif entered is False:
                for name in members:
                    situation["people"][name][REFUSAL] = {YEAR: False}
    return Simulation(situation=situation)


def snap(simulation):
    return (
        np.asarray(simulation.calculate("snap", 2026), dtype=np.float64)
        .round(2)
        .tolist()
    )


# The $629 x 0.94 grant costs 9 x $115 + 3 x $113 = $1,374.
# With the parent: 9 x $431 + 3 x $449. Child alone: 9 x $183 + 3 x $193.
@pytest.mark.parametrize(
    "used,months,answers,expected",
    [
        (3, MONTHS, [True] * 12, 2226),  # 3,600 - 1,374
        (0, MONTHS, [True] * 12, 2970),  # 2,226 + 3 x 248
        (3, MONTHS[:1], [True], 2226),  # January holds: 3,600 - 1,374
        (3, MONTHS[:2], [True, False], 4978),  # 5,226 - 248
        (3, MONTHS[6:], [True] * 6, 3714),  # 6 x 431 + 3 x 183 + 3 x 193
    ],
)
def test_later_refusal(used, months, answers, expected):
    simulation = build_home(["DC"], used)
    for month, answer in zip(months, answers, strict=True):
        simulation.set_input(REFUSAL, month, np.array([answer, False]))
    assert snap(simulation) == [expected]


@pytest.mark.parametrize(
    "eligible_months,expected",
    [
        (3, 894),  # 3 x 298
        (1, 298),  # 1 x 298
        (0, 0),  # 0 x 298
    ],
)
def test_later_time_limit(eligible_months, expected):
    simulation = build_home(["AR"])
    for index, month in enumerate(MONTHS):
        simulation.set_input(TIME_LIMIT, month, np.array([index < eligible_months]))
    assert snap(simulation) == [expected]


@pytest.mark.parametrize(
    "entered,expected",
    [
        (None, 5226),  # No refusal: 6,600 - 1,374
        (False, 5226),  # Annual false: 6,600 - 1,374
        (True, 2226),  # Monthly refusal: 3,600 - 1,374
    ],
)
def test_initial_refusal(entered, expected):
    assert snap(build_home(["DC"], entered=entered)) == [expected]


# In either order and at either entry time, DC gets 3,600 - 1,374
# and Arkansas gets the full 9 x 546 + 3 x 562.
@pytest.mark.parametrize("later", [True, False])
@pytest.mark.parametrize(
    "states,answers,expected",
    [
        (["DC", "AR"], [True, False, False, False], [2226, 6600]),
        (["AR", "DC"], [False, False, True, False], [6600, 2226]),
    ],
)
def test_refusal_beside_another_family(states, answers, expected, later):
    simulation = build_home(states, entered=None if later else True)
    if later:
        for month in MONTHS:
            simulation.set_input(REFUSAL, month, np.array(answers))
    assert snap(simulation) == expected
