import numpy as np
import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize("entries, payment", [({}, 0), ({2018: True}, 950)])
def test_payment_without_situation_rows(entries, payment):
    """A single worker with $50,000 in 2018 owes 2.5% x ($50,000 - $12,000) = $950
    for a full year without coverage and nothing without a reported gap."""
    simulation = Simulation(
        situation={
            "people": {
                "worker": {
                    "age": {2018: 40},
                    "employment_income": {2018: 50_000},
                    **({"lacks_required_health_coverage": entries} if entries else {}),
                }
            },
            "households": {"home": {"members": ["worker"]}},
        }
    )
    simulation.situation_input = None
    simulation._ltss_builder_input = None
    np.testing.assert_allclose(
        simulation.calculate("individual_shared_responsibility_payment", 2018),
        [payment],
        atol=0.005,
    )
