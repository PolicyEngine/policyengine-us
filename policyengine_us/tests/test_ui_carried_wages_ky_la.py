"""Kentucky and Louisiana UI wage tests for wages carried from an earlier year.

The model grows the last wages entered with incomes when a later year has none of
its own. The grown amounts have fractions of a cent. Rounding each to a cent could
refuse a claimant whose wages are exactly 1.5 times the high quarter, so these
claimants keep the dollar comparison.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

HIGH_QUARTERS = range(3_100, 40_100, 100)


def simulate(state, prefix):
    people, households = {}, {}
    for number, high in enumerate(HIGH_QUARTERS):
        name = f"claimant{number}"
        people[name] = {
            "age": {2026: 35, 2027: 36},
            f"{prefix}_high_quarter_wages": {2026: high},
            f"{prefix}_base_period_wages": {2026: 1.5 * high},
        }
        if state == "KY":
            people[name]["ky_ui_last_two_quarters_wages"] = {2026: high}
        households[f"household{number}"] = {
            "members": [name],
            "state_code": {2026: state, 2027: state},
        }
    return Simulation(situation={"people": people, "households": households})


@pytest.mark.parametrize("state, prefix", [("KY", "ky_ui"), ("LA", "la_ui")])
def test_wages_at_the_multiple(state, prefix):
    simulation = simulate(state, prefix)
    eligible = f"{prefix}_monetarily_eligible"

    # In the year entered, the wages meet the multiple exactly.
    assert simulation.calculate(eligible, 2026).all()

    # Carried to the next year, each claimant gets the answer that the stored
    # dollars give.
    high = simulation.calculate(f"{prefix}_high_quarter_wages", 2027)
    base = simulation.calculate(f"{prefix}_base_period_wages", 2027)
    in_dollars = base >= 1.5 * high
    np.testing.assert_array_equal(simulation.calculate(eligible, 2027), in_dollars)

    # Rounding to cents would refuse claimants here whom the dollars let in.
    in_cents = np.round(base.astype(float) * 100) >= np.round(
        1.5 * np.round(high.astype(float) * 100), 6
    )
    assert (in_dollars & ~in_cents).any()
