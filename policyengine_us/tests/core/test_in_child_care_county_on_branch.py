"""A county added after the Indiana child care ceiling was calculated."""

import numpy as np
import pytest

from policyengine_us import Simulation

SITUATION = {
    "people": {
        "child": {
            "age": {2025: 4},
            "in_ccdf_provider_type": {"2025-01": "LICENSED_CENTER"},
            "in_ccdf_eligible_child": {"2025-01": True},
        }
    },
    "households": {"household": {"members": ["child"], "state_code": {2025: "IN"}}},
}


@pytest.mark.parametrize(
    "variable, value",
    [
        ("county", "ADAMS_COUNTY_IN"),
        ("county_str", "ADAMS_COUNTY_IN"),
        ("county_fips", "18001"),
    ],
)
def test_a_county_added_on_a_branch_replaces_the_ceiling(variable, value):
    simulation = Simulation(situation=SITUATION)
    # No county: Marion County's sheet, 231 * 52 / 12.
    ceiling = simulation.calculate("in_ccdf_max_rate_per_child", "2025-01")
    assert ceiling[0] == pytest.approx(1_001, abs=0.01)
    branch = simulation.get_branch("with_county")
    branch.set_input(variable, 2025, np.array([value], dtype=object))
    # Adams County's sheet, 219 * 52 / 12.
    ceiling = branch.calculate("in_ccdf_max_rate_per_child", "2025-01")
    assert ceiling[0] == pytest.approx(949, abs=0.01)
