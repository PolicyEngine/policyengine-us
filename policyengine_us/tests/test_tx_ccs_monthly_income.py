import numpy as np

from policyengine_us import Simulation


def test_an_income_total_given_as_an_array_counts_for_every_family():
    members = ["parent", "child"]
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {2026: 35}, "employment_income": {2026: 60_000}},
                "child": {"age": {2026: 4}},
            },
            "spm_units": {"family": {"members": members}},
            "households": {"home": {"members": members, "state_code": {2026: "TX"}}},
        }
    )
    simulation.set_input("tx_ccs_countable_income", "2026-10", np.array([5_407.0]))

    # The total for October replaces $60,000 of wages. For two people, $5,407 x 12
    # = $64,884 is above the published limit of $5,406 x 12 = $64,872.
    eligible = simulation.calculate("tx_ccs_income_eligible", "2026-10")
    np.testing.assert_array_equal(eligible, [False])
