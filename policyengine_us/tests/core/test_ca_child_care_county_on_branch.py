"""A county added after the California child care ceiling was calculated."""

import numpy as np
import pytest

from policyengine_us import Simulation

SITUATION = {
    "people": {
        "child": {
            "age": {2026: 7},
            "childcare_hours_per_week": {2026: 40},
            "ca_calworks_child_care_provider_category": {
                "2026-01": "CHILD_CARE_CENTER"
            },
            "ca_calworks_child_care_child_age_eligible": {2026: True},
        }
    },
    "households": {"household": {"members": ["child"], "state_code": {2026: "CA"}}},
}


@pytest.mark.parametrize(
    "variable, value",
    [
        ("county", "ALAMEDA_COUNTY_CA"),
        ("county_str", "ALAMEDA_COUNTY_CA"),
        ("county_fips", "06001"),
    ],
)
def test_a_county_added_on_a_branch_replaces_the_ceiling(variable, value):
    simulation = Simulation(situation=SITUATION)
    # No county: Los Angeles County's school-age ceiling, a week.
    ceiling = simulation.calculate("ca_calworks_child_care_payment_standard", "2026-01")
    assert ceiling[0] == pytest.approx(277.15, abs=0.01)
    branch = simulation.get_branch("with_county")
    branch.set_input(variable, 2026, np.array([value], dtype=object))
    # Alameda County's.
    ceiling = branch.calculate("ca_calworks_child_care_payment_standard", "2026-01")
    assert ceiling[0] == pytest.approx(301.25, abs=0.01)
