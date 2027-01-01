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


def test_an_array_over_typed_entries_counts_for_everyone():
    # Gains took up what the other owner entered for 2024. The 900 is new.
    other = {OWN: {"2024": 2_000}, GAINS: {"2024": 1_000}}
    simulation = _owners({"owner": {OWN: {"2024": 3_000, "2025": 500}}, "other": other})
    simulation.set_input(OWN, 2025, np.array([500.0, 900.0]))
    assert simulation.calculate(TOTAL, 2025).tolist() == [500, 900]


def _raise_gains(simulation):
    """What marginal_tax_rate_on_capital_gains does: a branch with higher gains."""
    gains = "long_term_capital_gains_before_response"
    raised = simulation.get_branch("raised")
    raised.set_input(gains, 2025, simulation.calculate(gains, 2025) + 1_000)
    return raised


def test_stored_gains_of_the_year_are_an_entry():
    # The total of 2024 doesn't project, so the loss counts only with an entry
    # of gains for 2025. Then it keeps its 5,000.
    people = {"owner": {OWN: {"2024": 5_000}, "capital_gains": {"2024": -5_000}}}
    simulation = _owners(people)
    simulation.set_input(GAINS, 2025, np.array([1_200.0]))
    for branch in (simulation, _raise_gains(simulation)):
        assert branch.calculate(TOTAL, 2025) == [5_000]


def test_gains_raised_for_a_marginal_rate_are_no_entry():
    # With an entry of gains for 2025 the loss would keep its 3,000. A raise
    # isn't one, so the loss projects on both branches: 3,000 -> 3,775.08.
    simulation = _owners({"owner": {OWN: {"2024": 3_000}, GAINS: {"2024": -3_000}}})
    for branch in (simulation, _raise_gains(simulation)):
        np.testing.assert_allclose(branch.calculate(TOTAL, 2025), [3_775.08], atol=0.01)
