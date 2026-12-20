import numpy as np

from policyengine_us import Simulation
from policyengine_us.system import system


def _wy_situation(annual_cash: float) -> dict:
    return {
        "people": {"adult": {"age": {"2026": 30}}},
        "spm_units": {
            "unit": {
                "members": ["adult"],
                "spm_unit_cash_assets": {"2026": annual_cash},
            }
        },
        "households": {
            "household": {
                "members": ["adult"],
                "state_code": {"2026": "WY"},
            }
        },
    }


def test_branch_cash_override_invalidates_cached_wy_power_eligibility():
    simulation = Simulation(
        situation=_wy_situation(6_000),
        tax_benefit_system=system,
    )
    np.testing.assert_array_equal(
        simulation.calculate("wy_power_resources_eligible", "2026-07"),
        [False],
    )

    branch = simulation.get_branch("reported_zero_cash")
    branch.set_input("wy_power_reported_cash_assets", "2026-07", [0.0])
    np.testing.assert_array_equal(
        branch.calculate("wy_power_resources_eligible", "2026-07"),
        [True],
    )
    np.testing.assert_array_equal(
        simulation.calculate("wy_power_resources_eligible", "2026-07"),
        [False],
    )


def test_branch_parcel_override_invalidates_cached_wy_power_eligibility():
    simulation = Simulation(
        situation=_wy_situation(0),
        tax_benefit_system=system,
    )
    np.testing.assert_array_equal(
        simulation.calculate("wy_power_resources_eligible", "2026-07"),
        [True],
    )

    branch = simulation.get_branch("reported_parcels")
    branch.set_input(
        "wy_power_nonexempt_parcel_equities", "2026-07", ["[6000, -2000]"]
    )
    np.testing.assert_array_equal(
        branch.calculate("wy_power_resources_eligible", "2026-07"),
        [False],
    )
    np.testing.assert_array_equal(
        simulation.calculate("wy_power_resources_eligible", "2026-07"),
        [True],
    )
