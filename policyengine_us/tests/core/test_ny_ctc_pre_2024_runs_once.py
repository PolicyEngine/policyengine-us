"""New York's pre-2024 child credit must not make core repeat a calculation.

The credit is in effect again from 2028. Its formula recalculates the federal
credit in a branch. An input set on that branch after the formula has read from
it makes the value it read out of date, so core discards the results and runs
the outermost calculation again, up to ten times. Marginal tax rates and labor
supply responses nest such calculations, which multiplies the repeats.
"""

from collections import Counter

import pytest
from policyengine_core.simulations import Simulation as CoreSimulation

from policyengine_us import Simulation

YEAR = 2028


def new_york_family():
    members = ["parent", "spouse", "child"]
    return {
        "people": {
            "parent": {"age": {YEAR: 40}, "employment_income": {YEAR: 60_000}},
            "spouse": {"age": {YEAR: 38}, "employment_income": {YEAR: 25_000}},
            "child": {"age": {YEAR: 8}},
        },
        "tax_units": {"tax_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "spm_units": {"spm_unit": {"members": members}},
        "marital_units": {
            "couple": {"members": ["parent", "spouse"]},
            "child_unit": {"members": ["child"]},
        },
        "households": {
            "household": {"members": members, "state_code": {YEAR: "NY"}},
        },
    }


@pytest.fixture
def formula_runs(monkeypatch):
    """Count the formulas core runs, by variable and branch."""
    runs = Counter()
    run_formula = CoreSimulation._run_formula

    def counting_run_formula(simulation, variable, population, period):
        name = variable if isinstance(variable, str) else variable.name
        runs[name, simulation.branch_name] += 1
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(CoreSimulation, "_run_formula", counting_run_formula)
    return runs


def test_net_income_runs_the_ny_credit_once(formula_runs):
    simulation = Simulation(situation=new_york_family())

    simulation.calculate("household_net_income", YEAR)

    # 33% of the pre-2018 federal credit of $1,000 for one child.
    credit = simulation.calculate("ny_ctc_pre_2024", YEAR)
    assert credit.tolist() == pytest.approx([330])
    assert formula_runs["household_net_income", "default"] == 1
    assert formula_runs["ny_ctc_pre_2024", "default"] == 1
