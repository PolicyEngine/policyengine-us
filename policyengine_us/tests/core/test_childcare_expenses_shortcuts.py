"""childcare_expenses asks the states' child care programs only when needed.

The programs are slow, and many branches ask for the costs. childcare_expenses
skips the programs while nothing can move it from zero, and Missouri TANF's two
budgets for a non-parent caretaker find the year's costs already calculated.
YAML tests check the amounts. These watch which formulas run, so a lost
shortcut shows without timing anything.
"""

from collections import Counter

import numpy as np
import pytest
from policyengine_core.periods import ETERNITY, MONTH
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.variables import Variable

from policyengine_us import Simulation
from policyengine_us.entities import SPMUnit
from policyengine_us.variables.gov.hhs.ccdf.child_care_subsidies_above_provider_bills import (
    COMPARED_PAYMENTS,
    PAYMENTS_ABOVE_BILLS,
)
from policyengine_us.variables.gov.hhs.ccdf.regular_child_care_charges_providers_absorb import (
    REGULAR_CARE_WRITE_OFFS,
)
from policyengine_us.variables.household.expense.childcare.childcare_expenses import (
    PAYMENTS,
)

YEAR = 2026
JANUARY = "2026-01"


class child_care_subsidies(Variable):
    # Stored for all time, where the model calculates it each year.
    value_type = float
    entity = SPMUnit
    label = "Child care subsidies"
    definition_period = ETERNITY


class StoreSubsidiesForAllTime(Reform):
    def apply(self):
        self.update_variable(child_care_subsidies)


def home(state, charge=None, adult=None):
    """An adult and a child, with the child's yearly charge if there is one."""
    members = ["adult", "child"]
    child = {"age": {YEAR: 6}, "is_tax_unit_dependent": {YEAR: True}}
    if charge is not None:
        child["pre_subsidy_childcare_expenses"] = {YEAR: charge}
    return {
        "people": {"adult": {"age": {YEAR: 55}, **(adult or {})}, "child": child},
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {"spm_unit": {"members": members}},
        "households": {"household": {"members": members, "state_code": {YEAR: state}}},
    }


def missouri_caretaker():
    """A grandparent with $420 a month in wages and $102 in child care."""
    adult = {
        "employment_income": {YEAR: 5_040},
        "mo_tanf_is_non_parent_caretaker": {YEAR: True},
    }
    return Simulation(situation=home("MO", charge=1_224, adult=adult))


def calculate(monkeypatch, simulation, variable, period):
    """The amounts, and the formula runs for them by variable and branch."""
    runs = Counter()
    original = CoreSimulation._run_formula

    def run_formula(running, calculated, population, when):
        runs[calculated.name, running.branch_name] += 1
        return original(running, calculated, population, when)

    with monkeypatch.context() as patch:
        patch.setattr(CoreSimulation, "_run_formula", run_formula)
        return simulation.calculate(variable, period).tolist(), runs


@pytest.mark.parametrize("charge", [None, 0, 1])
def test_the_programs_run_only_with_a_charge(monkeypatch, charge):
    simulation = Simulation(situation=home("AR", charge))
    amounts, runs = calculate(monkeypatch, simulation, "childcare_expenses", YEAR)
    assert amounts == [charge or 0]
    assert (runs["child_care_subsidies", "default"] > 0) == bool(charge)


def test_an_entry_of_any_payment_asks_the_programs(monkeypatch):
    """The names come from the lists that the totals add up. A program that
    joins one of the lists is covered without a change here."""
    simulation = Simulation(situation=home("AR"))
    system = simulation.tax_benefit_system
    programs = system.parameters(
        f"{YEAR}-01-01"
    ).gov.hhs.ccdf.child_care_subsidy_programs
    assert {"co_child_care_subsidies", "mo_child_care_subsidies"} <= set(programs)
    asked = Counter()
    original = CoreSimulation._run_formula

    def run_formula(running, variable, population, when):
        if variable.name in PAYMENTS:
            # Only the question matters here, and the programs are slow.
            asked[running.branch_name] += 1
            return population.filled_array(0.0)
        return original(running, variable, population, when)

    monkeypatch.setattr(CoreSimulation, "_run_formula", run_formula)
    names = [
        *PAYMENTS,
        *programs,
        *COMPARED_PAYMENTS,
        *PAYMENTS_ABOVE_BILLS,
        *REGULAR_CARE_WRITE_OFFS.values(),
        "vt_ccfap_assigned_family_share",
    ]
    for name in names:
        branch = simulation.get_branch(f"enters_{name}")
        monthly = system.variables[name].definition_period == MONTH
        count = branch.get_variable_population(name).count
        branch.set_input(name, JANUARY if monthly else YEAR, np.ones(count))
        branch.calculate("childcare_expenses", YEAR)
    assert [name for name in names if not asked[f"enters_{name}"]] == []
    # Without an entry nothing asks for them.
    assert simulation.calculate("childcare_expenses", YEAR).tolist() == [0]
    assert not asked[simulation.branch_name]


@pytest.mark.parametrize(
    "charge, subsidy, expense",
    [
        (1_200, 500, 700),
        (501, 500, 1),
        (0, 500, 0),
        (0, None, 0),
    ],
)
def test_a_reform_can_store_the_subsidies_for_all_time(charge, subsidy, expense):
    simulation = Simulation(
        situation=home("MO", charge), reform=StoreSubsidiesForAllTime
    )
    if subsidy is not None:
        simulation.set_input("child_care_subsidies", YEAR, [subsidy])
    assert simulation.calculate("childcare_expenses", YEAR).tolist() == [expense]


@pytest.mark.parametrize("variable", ["mo_tanf", "household_net_income"])
def test_missouri_budgets_find_the_costs_calculated(monkeypatch, variable):
    """Each month opens a budget with the caretaker and one without. Both deduct
    the year's costs, which the test of the caretaker's need has calculated."""
    simulation = missouri_caretaker()
    _, runs = calculate(monkeypatch, simulation, variable, YEAR)
    branches = {
        name: {branch for ran, branch in runs if ran == name and "_npcr_" in branch}
        for name in ("mo_tanf", "childcare_expenses")
    }
    assert len(branches["mo_tanf"]) >= 24
    assert not branches["childcare_expenses"]
    # $234 - ($200 - $102) = $136 a month, as child_care_costs.yaml works out.
    assert simulation.calculate("mo_tanf", YEAR).tolist() == [12 * 136]
