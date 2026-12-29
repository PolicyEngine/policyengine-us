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
