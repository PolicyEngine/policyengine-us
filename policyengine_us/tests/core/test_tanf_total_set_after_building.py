"""An earnings total set after a simulation was built counts farm profit once."""

import numpy as np
import pytest

from policyengine_us import Simulation


def test_total_set_after_building_counts_farm_profit_once():
    members = ["parent", "older", "younger"]
    simulation = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {"2026": 35},
                    "farm_operations_income": {"2026": 6_000},
                },
                "older": {"age": {"2026": 8}},
                "younger": {"age": {"2026": 5}},
            },
            "tax_units": {"unit": {"members": members}},
            "spm_units": {"unit": {"members": members}},
            "households": {
                "home": {"members": members, "state_code": {"2026": "NY"}},
            },
        }
    )
    simulation.set_input("tanf_gross_earned_income", "2026", np.array([6_000, 0, 0]))

    months = [
        simulation.calculate("ny_tanf", f"2026-{month:02}")[0] for month in range(1, 13)
    ]

    # $500 a month once: 5 * (389 - 30) + 7 * (389 - 25) = 4,343.
    assert sum(months) == pytest.approx(4_343, abs=0.01)
