"""Check Oregon kicker inputs and cache behavior on a branch."""

import pytest

from policyengine_us import Simulation


def _simulation_with_prior_tax(reported):
    first_tax = {"2025": 3_000}
    if reported is not None:
        first_tax["2024"] = reported
    return Simulation(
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
    simulation = _simulation_with_prior_tax(reported)
    branch = simulation.get_branch("kicker")
    assert branch.calculate("or_kicker", 2025) == pytest.approx(original)
    branch.set_input("or_income_tax_before_credits", 2024, replacement)
    assert branch.calculate("or_kicker", 2025) == pytest.approx(updated)
    assert simulation.calculate("or_kicker", 2025) == pytest.approx(original)


def test_delete_sparse_prior_year_tax_on_fresh_branch():
    simulation = _simulation_with_prior_tax(2_000)
    branch = simulation.get_branch("delete_tax")
    branch.delete_arrays("or_income_tax_before_credits", 2024)
    # Both units use 3,000 × 9.863% after the branch deletes the 2024 report.
    assert branch.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])
    # The parent retains A's report: 2,000 × 9.863%.
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])


def test_add_and_delete_prior_year_other_state_credit():
    simulation = _simulation_with_prior_tax(2_000)
    branch = simulation.get_branch("change_credit")
    assert branch.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
    credit = "or_credit_for_taxes_paid_to_another_state"
    branch.set_input(credit, 2024, [315, 0])
    # A: (2,000 − 315) × 9.863% = 166.19155. B stays on the proxy.
    assert branch.calculate("or_kicker", 2025) == pytest.approx([166.19155, 295.89])
    branch.delete_arrays(credit, 2024)
    # Core deletes the input and keeps values already calculated from it.
    branch.drop_computed_arrays()
    assert branch.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
