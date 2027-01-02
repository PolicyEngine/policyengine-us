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
# D.C. resets June 1. June does not count, July-September use the allowance.
# With three used, a January refusal leaves the child alone in Jan-May.
# With none used, Jan-May do not count. A July refusal leaves Jan-Jun exempt.
@pytest.mark.parametrize(
    "used,months,answers,expected",
    [
        (3, MONTHS, [True] * 12, 3218),  # Jan-May 5x183, Jun-Sep 4x431, Oct-Dec 3x193
        (0, MONTHS, [True] * 12, 4458),  # Jan-Sep 9x431, Oct-Dec 3x193
        (3, MONTHS[:1], [True], 3218),  # Jan-May 5x183, Jun-Sep 4x431, Oct-Dec 3x193
        (3, MONTHS[:2], [True, False], 4978),  # 5,226 - 248
        (3, MONTHS[6:], [True] * 6, 4458),  # Jan-Sep 9x431, Oct-Dec 3x193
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
        # June reset, July-September count. Jan-May 5x183, Jun-Sep 4x431,
        # Oct-Dec 3x193.
        (True, 3218),
    ],
)
def test_initial_refusal(entered, expected):
    assert snap(build_home(["DC"], entered=entered)) == [expected]


# In either order and at either entry time, D.C. resets in June and counts
# July-September. Jan-May 5 x 183, Jun-Sep 4 x 431, Oct-Dec 3 x 193.
# Arkansas gets the full 9 x 546 + 3 x 562.
@pytest.mark.parametrize("later", [True, False])
@pytest.mark.parametrize(
    "states,answers,expected",
    [
        (["DC", "AR"], [True, False, False, False], [3218, 6600]),
        (["AR", "DC"], [False, False, True, False], [6600, 3218]),
    ],
)
def test_refusal_beside_another_family(states, answers, expected, later):
    simulation = build_home(states, entered=None if later else True)
    if later:
        for month in MONTHS:
            simulation.set_input(REFUSAL, month, np.array(answers))
    assert snap(simulation) == expected


# 7 USC 2015(d), (o): compliant months preserve the three-month allowance.
# Child alone gets 9 x 298 + 3 x 306 = 3,600. Each covered month through
# September adds 546 - 298 = 248. Both all year get 9 x 546 + 3 x 562.
@pytest.mark.parametrize(
    "age,teen,used,january,later,months,expected",
    [
        (40, 16, 3, True, False, MONTHS[1:], 6352),  # 6,600 - 248
        (41, 16, 3, False, True, MONTHS[1:], 3848),  # 3,600 + 248
        (47, 15, 0, True, False, MONTHS[1:2], 6600),  # Only January counts.
        (48, 15, 0, False, True, MONTHS[1:2], 4592),  # 3,600 + 4 x 248
        (41, 17, 3, None, True, MONTHS[1:], 3848),  # 3,600 + 248
    ],
)
def test_arkansas_update(age, teen, used, january, later, months, expected):
    parent = {"age": {YEAR: age}, "snap_abawd_countable_months_used": {YEAR: used}}
    people = {"parent": parent, "child": {"age": {YEAR: teen}}}
    units = {"home": {"members": ["parent", "child"]}}
    answers = [later, False]
    amounts = [expected]
    if january is None:
        people["neighbor"] = {"age": {YEAR: 40}, REFUSAL: {MONTHS[0]: False}}
        people["teen"] = {"age": {YEAR: 16}}
        units["other"] = {"members": ["neighbor", "teen"]}
        answers.extend([False, False])
        amounts.append(6600)
    else:
        parent[REFUSAL] = {MONTHS[0]: january}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": units,
            "families": units,
            "spm_units": units,
            "marital_units": {name: {"members": [name]} for name in people},
            "households": {
                name: {**unit, "state_code": {YEAR: "AR"}}
                for name, unit in units.items()
            },
        }
    )
    for month in months:
        simulation.set_input(REFUSAL, month, np.array(answers))
    # Arkansas TEA pays 12 x $162.
    assert simulation.calculate("tanf", 2026).tolist() == [1944] * len(units)
    assert snap(simulation) == amounts
