"""Check that cached kicker values follow prior-year inputs on a branch."""

import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize(
    ("reported", "replacement", "original", "updated"),
    [
        pytest.param(None, [2_000, 0], [295.89, 295.89], [197.26, 0], id="add"),
        pytest.param(2_000, [1_000, 0], [197.26, 295.89], [98.63, 0], id="replace"),
    ],
)
def test_cached_kicker_uses_new_prior_year_tax(
    reported, replacement, original, updated
):
    first_tax = {"2025": 3_000}
    if reported is not None:
        first_tax["2024"] = reported
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": first_tax},
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    branch = simulation.get_branch("kicker")
    assert branch.calculate("or_kicker", 2025) == pytest.approx(original)
    branch.set_input("or_income_tax_before_credits", 2024, replacement)
    assert branch.calculate("or_kicker", 2025) == pytest.approx(updated)
    assert simulation.calculate("or_kicker", 2025) == pytest.approx(original)
