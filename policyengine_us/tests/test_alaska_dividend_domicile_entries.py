"""Alaska's dividend: each person's own answer on U.S. domicile counts."""

import pytest

from policyengine_us import Simulation


def dividends(first, second, status="immigration_status"):
    """2026 dividends of two workers who live in homes of their own."""
    people = {
        name: {
            "age": {2026: 40},
            status: {2025: "NONIMMIGRANT", 2026: "NONIMMIGRANT"},
            "ak_nonimmigrant_status_allows_us_domicile": answers,
        }
        for name, answers in (("first", first), ("second", second))
    }
    homes = {
        name: {"members": [name], "state_code": {2025: "AK", 2026: "AK"}}
        for name in people
    }
    simulation = Simulation(situation={"people": people, "households": homes})
    return simulation.calculate("ak_permanent_fund_dividend", 2026).tolist()


@pytest.mark.parametrize("status", ["immigration_status", "immigration_status_str"])
def test_an_answer_for_2026_alone_holds_beside_a_full_history(status):
    # 15 AAC 23.154(a): $1,000 for each worker whose status permits U.S. domicile.
    current, both_years = {2026: True}, {2025: True, 2026: True}
    assert dividends(current, both_years, status) == [1_000, 1_000]
    assert dividends(both_years, current, status) == [1_000, 1_000]


def test_a_no_for_2025_stays_with_its_own_worker():
    assert dividends({2026: True}, {2025: False, 2026: True}) == [1_000, 0]


DOMICILE = "ak_nonimmigrant_status_allows_us_domicile"


def payments(answers, axis=None):
    people = {}
    for name, entries in zip(("zoe", "amy", "lee"), answers):
        people[name] = {
            "age": {2026: 40},
            "immigration_status": {2025: "NONIMMIGRANT", 2026: "NONIMMIGRANT"},
        }
        if entries is not None:
            people[name][DOMICILE] = entries
    homes = {
        name: {"members": [name], "state_code": {2025: "AK", 2026: "AK"}}
        for name in people
    }
    situation = {"people": people, "households": homes}
    if axis is not None:
        situation["axes"] = [
            [dict(name=DOMICILE, period="2025", min=0, max=1, count=2, **axis)]
        ]
    simulation = Simulation(situation=situation)
    return (
        simulation.calculate("ak_permanent_fund_dividend", 2026).tolist(),
        simulation.calculate("ak_energy_relief", 2026).tolist(),
    )


def test_domicile_axis_beside_a_fixed_answer_and_a_missing_answer():
    # 15 AAC 23.154(a): a visa requiring foreign residence in 2025
    # rules out both the $1,000 dividend and $200 energy relief in 2026.
    answers = [{2025: True, 2026: True}, {2026: True}, {2026: True}]
    assert payments(answers, {"index": 1}) == (
        [1_000, 0, 1_000, 1_000, 1_000, 1_000],
        [200, 0, 200, 200, 200, 200],
    )


def test_default_axis_index_leaves_both_neighbours_without_history():
    assert payments([{2026: True} for _ in range(3)], {}) == (
        [0, 1_000, 1_000, 1_000, 1_000, 1_000],
        [0, 200, 200, 200, 200, 200],
    )


@pytest.mark.parametrize(
    "answer, dividend, relief", [(True, 1_000, 200), (False, 0, 0), (None, 0, 0)]
)
def test_without_history_or_axis(answer, dividend, relief):
    answers = [{2026: answer} if answer is not None else None for _ in range(3)]
    assert payments(answers) == ([dividend] * 3, [relief] * 3)


def test_domicile_sources_across_dimensions_and_parallel_axes():
    from copy import deepcopy

    from policyengine_us.tools.alaska_pfd_inputs import record_alaska_pfd_input_sources

    bounds = {"min": 0, "max": 1, "count": 2}
    situation = {
        "people": {"zoe": {DOMICILE: {"2026": True}}, "amy": {}, "lee": {}},
        "axes": [
            [dict(bounds, name="age"), dict(bounds, name=DOMICILE)],
            [dict(bounds, name=DOMICILE, index=2, period="2024")],
        ],
    }
    original = deepcopy(situation)
    people = record_alaska_pfd_input_sources(situation, "2025")["people"]
    assert situation == original
    source = "ak_pfd_domicile_input_source"
    assert people["zoe"][source] == {"2025": 1, "2026": 1}
    assert source not in people["amy"]
    assert people["lee"][source] == {"2024": 1}
