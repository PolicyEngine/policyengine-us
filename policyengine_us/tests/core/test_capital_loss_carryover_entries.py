"""Capital loss carryovers of earlier years in calculations that YAML can't state.

The YAML cases of the two totals hold the rules. These are about who entered
what: a calculation without a list of people, a chart, and a stored array.
"""

import numpy as np

from policyengine_us import Simulation

OWN = "own_long_term_capital_loss_carryover"
GAINS = "long_term_capital_gains"
TOTAL = "total_long_term_capital_loss_carryover"


def _owners(people, **chart):
    groups = ("families", "spm_units", "marital_units", "tax_units", "households")
    members = {name: {"members": [name]} for name in people}
    return Simulation(
        situation={"people": people, **{group: members for group in groups}, **chart}
    )


def test_entries_without_people_project_as_before():
    simulation = Simulation(situation={OWN: {"2024": 3_000}, GAINS: {"2024": 1_000}})
    # No person's history is known, so the amount projects: 3,000 -> 3,775.08.
    np.testing.assert_allclose(simulation.calculate(TOTAL, 2025), [3_775.08], atol=0.01)
    assert simulation.calculate(TOTAL, 2024) == [3_000]


def test_chart_of_one_persons_total_leaves_the_others_loss():
    loss = {OWN: {"2024": 5_000}, GAINS: {"2024": -5_000, "2025": 0}}
    axis = {"name": "capital_gains", "period": "2024", "index": 1}
    simulation = _owners(
        {"owner": loss, "other": {}},
        axes=[[{**axis, "min": 0, "max": 1_000, "count": 2}]],
    )
    assert simulation.calculate(TOTAL, 2025).tolist() == [5_000, 0, 5_000, 0]


def test_chart_of_one_persons_total_leaves_the_others_gains_in_arizona():
    axis = {"name": "capital_gains", "period": "2025", "index": 1}
    owners = {"owner": {GAINS: {"2025": 2_000}}, "other": {}}
    simulation = _owners(
        owners,
        axes=[[{**axis, "min": 0, "max": 1_000, "count": 2}]],
        households={
            name: {"members": [name], "state_code": {"2025": "AZ"}} for name in owners
        },
    )
    line_d = simulation.calculate("az_property_tax_credit_capital_gains", 2025)
    assert line_d.tolist() == [2_000, 0, 2_000, 1_000]


def test_stored_gains_of_an_earlier_year_use_the_loss_up():
    simulation = _owners({"owner": {OWN: {"2024": 3_000}, GAINS: {"2025": 1_200}}})
    simulation.set_input(GAINS, 2024, np.array([1_000.0]))
    assert simulation.calculate(TOTAL, 2025) == [0]


def test_marginal_rate_leaves_the_carryover_alone():
    # Both project to 3,775.08, so income stays at zero in the credit, and a
    # raise of stored gains for 2025 isn't an entry.
    people = {"owner": {OWN: {"2024": 3_000}, GAINS: {"2024": -3_000}}}
    simulation = _owners(people)
    raised = simulation.get_branch("raised")
    before = simulation.calculate("long_term_capital_gains_before_response", 2025)
    raised.set_input("long_term_capital_gains_before_response", 2025, before + 1_000)
    for branch in (simulation, raised):
        np.testing.assert_allclose(branch.calculate(TOTAL, 2025), [3_775.08], atol=0.01)
