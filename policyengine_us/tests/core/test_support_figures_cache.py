"""Cached support results must follow figures entered later.

The policy cases are in YAML. These tests exercise Core's branch caches and
input storage, which need the Python API: a support figure added, changed or
deleted after a result was calculated, for the same year or an earlier one.
The small system reuses the production variable classes and shares read-only
country parameters, so no other country model is built.
"""

import numpy as np
import pytest
from policyengine_core.simulations import Simulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

from policyengine_us.entities import Household, Person, TaxUnit
from policyengine_us.system import system as country_system

YEAR = 2026
PAYMENTS = "care_and_support_payments_from_tax_filer"
COSTS = "care_and_support_costs"
ENTERED_SHARE = "share_of_care_and_support_costs_paid_by_tax_filer"
SHARE = "effective_share_of_care_and_support_costs_paid_by_tax_filer"
TEST = "tax_filer_provides_over_half_of_support"


@pytest.fixture(scope="module")
def small_system():
    result = TaxBenefitSystem(entities=[Person, TaxUnit, Household])
    names = (
        PAYMENTS,
        COSTS,
        ENTERED_SHARE,
        SHARE,
        TEST,
        "is_claimed_under_multiple_support_agreement",
        "estimated_care_and_support_costs",
        "qualified_tuition_expenses",
        "state_group_str",
    )
    result.add_variables(*(type(country_system.variables[name]) for name in names))
    result.parameters = country_system.parameters
    return result


def two_parents(system):
    """Parent A gets 60% in 2024. Nothing is entered for parent B."""
    return Simulation(
        tax_benefit_system=system,
        situation={
            "people": {
                "parent_a": {PAYMENTS: {2024: 6_000}, COSTS: {2024: 10_000}},
                "parent_b": {},
            },
            "households": {
                "home": {
                    "members": ["parent_a", "parent_b"],
                    "state_group_str": {
                        year: "CONTIGUOUS_US" for year in (2024, 2025, YEAR)
                    },
                }
            },
        },
    )


def assert_results(simulation, shares, met):
    np.testing.assert_allclose(simulation.calculate(SHARE, YEAR), shares, rtol=1e-6)
    np.testing.assert_array_equal(simulation.calculate(TEST, YEAR), met)


# Each change is a list of (variable, year, amounts for A and B).
CHANGES = {
    "B adds both amounts for the year": (
        [(PAYMENTS, YEAR, [0, 3_000]), (COSTS, YEAR, [0, 10_000])],
        [0.6, 0.3],
        [True, False],
    ),
    # 3,000 is under half of the 2026 guideline, 15,960.
    "B adds only a payment": ([(PAYMENTS, YEAR, [0, 3_000])], [0.6, 0], [True, False]),
    "B adds only the costs": ([(COSTS, YEAR, [0, 10_000])], [0.6, 0], [True, False]),
    "B adds figures for a year between": (
        [(PAYMENTS, 2025, [0, 3_000]), (COSTS, 2025, [0, 10_000])],
        [0.6, 0.3],
        [True, False],
    ),
    "A stops paying": ([(COSTS, YEAR, [10_000, 0])], [0, 0], [False, True]),
    "A's earlier payment changes": (
        [(PAYMENTS, 2024, [4_800, 0])],
        [0.48, 0],
        [False, True],
    ),
    "B adds a share": ([(ENTERED_SHARE, YEAR, [0, 0.4])], [0.6, 0.4], [True, False]),
}


@pytest.mark.parametrize("change", CHANGES)
def test_branch_input_replaces_cached_result(small_system, change):
    inputs, shares, met = CHANGES[change]
    simulation = two_parents(small_system)
    assert_results(simulation, [0.6, 0], [True, True])

    branch = simulation.get_branch("changed")
    # Calculated on the branch too, so its own cache must be dropped.
    assert_results(branch, [0.6, 0], [True, True])
    for name, year, amounts in inputs:
        branch.set_input(name, year, amounts)
    assert_results(branch, shares, met)
    assert_results(simulation, [0.6, 0], [True, True])


@pytest.mark.parametrize("on_branch", [False, True])
@pytest.mark.parametrize("change", CHANGES)
def test_changed_inputs_match_a_new_simulation(small_system, change, on_branch):
    """After the calculated values are dropped, nothing of the old result is left.

    Core keeps a calculated value on the main simulation when an input changes,
    and on either one when an input is deleted, so the test drops them.
    """
    inputs, shares, met = CHANGES[change]
    simulation = two_parents(small_system)
    if on_branch:
        simulation = simulation.get_branch("changed")
    assert_results(simulation, [0.6, 0], [True, True])

    for name, year, amounts in inputs:
        simulation.set_input(name, year, amounts)
    simulation.drop_computed_arrays()
    assert_results(simulation, shares, met)

    # Delete what was entered. Only the 2024 figures are entered again.
    for name, year, _ in inputs:
        simulation.delete_arrays(name, year)
    simulation.set_input(PAYMENTS, 2024, [6_000, 0])
    simulation.drop_computed_arrays()
    assert_results(simulation, [0.6, 0], [True, True])
