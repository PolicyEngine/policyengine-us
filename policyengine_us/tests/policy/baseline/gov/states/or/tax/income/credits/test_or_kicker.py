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


def test_sole_tax_unit_without_members_keeps_filer():
    simulation = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"h": {"members": ["a"], "state_code": {"2025": "OR"}}},
            "tax_units": {
                "tu": {
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                }
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26])


def test_inferred_tax_units_preserve_person_order_and_id_collisions():
    simulation = Simulation(
        situation={
            "people": {"tu": {}, "b": {}, "c": {}},
            "households": {
                "h1": {"members": ["tu"], "state_code": {"2025": "OR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "OR"}},
                "h3": {"members": ["c"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "tu": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                },
            },
            "axes": [
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2024",
                        "min": 1_000,
                        "max": 1_000,
                        "count": 1,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    # Declared order: explicit 'tu' (member b), then unassigned 'tu' -> 'tu_' (index 1), then 'c'.
    assert list(simulation.populations["tax_unit"].ids) == ["tu0", "tu_0", "c0"]
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26, 98.63, 0])


def test_sparse_direct_kicker_base_preserves_other_unit_prior_year_tax():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_tax_before_credits_in_prior_year": {"2025": 1_000},
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                },
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([98.63, 197.26])


def test_delete_sparse_prior_year_tax_via_simulation_builder_and_microsimulation():
    from policyengine_core.data import Dataset
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem, Microsimulation

    situation = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2025": 3_000},
            },
        },
    }
    tbs = CountryTaxBenefitSystem()
    builder_sim = SimulationBuilder().build_from_entities(
        tbs, tbs.preprocess_situation(situation, 2025)
    )
    assert builder_sim.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
    builder_sim.delete_arrays("or_income_tax_before_credits", 2024)
    builder_sim.drop_computed_arrays()
    assert builder_sim.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])

    # Export sparse inputs to a Microsimulation and delete there as well.
    us_sim = Simulation(situation=situation)
    df = us_sim.to_input_dataframe()
    ids = list(range(len(df)))
    for col in (
        "person_id__2025",
        "person_household_id__2025",
        "person_tax_unit_id__2025",
        "person_family_id__2025",
        "person_spm_unit_id__2025",
        "person_marital_unit_id__2025",
    ):
        if col not in df.columns:
            df[col] = ids
    df["state_code__2025"] = ["OR", "OR"]
    df["or_income_tax_before_credits__2025"] = [3_000.0, 3_000.0]
    msim = Microsimulation(dataset=Dataset.from_dataframe(df, 2025))
    assert msim.calculate("or_kicker", 2025).values == pytest.approx([197.26, 295.89])
    msim.delete_arrays("or_income_tax_before_credits", 2024)
    msim.drop_computed_arrays()
    assert msim.calculate("or_kicker", 2025).values == pytest.approx([295.89, 295.89])
