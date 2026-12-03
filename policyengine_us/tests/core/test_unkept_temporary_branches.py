"""Formulas that need a changed copy of their simulation use a temporary branch.

``marginal_tax_rate`` and its component rates (through
``marginal_earnings_change``), ``marginal_tax_rate_on_capital_gains``,
``employer_ss_tax_income_tax_revenue`` and
``employer_medicare_tax_income_tax_revenue`` each calculate in a branch of the
simulation with changed inputs or a neutralized variable, then must leave no
branch behind. They create the branch with policyengine-core's
``Simulation.temporary_branch``, which keeps it in a plain simulation's
``branches`` only while the block runs, removes it even when the calculation
inside raises, and never keeps it in a read-only simulation
(``Simulation.make_read_only``). Removing the branch by name instead raised
``KeyError`` on a read-only simulation, and left the branch registered after
an error.

Cost: the file builds eight one-person simulations, four of them with the
employer payroll tax reform. Most of the time goes to the employer revenue
formulas, each of which copies the tax-benefit system for its branch, and to
building the reformed simulations.
"""

from contextlib import contextmanager

import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem

from policyengine_us import Simulation
from policyengine_us.variables.household import marginal_tax_rate_helpers

YEAR = 2024


def one_person_household(**person_inputs):
    """A California household of one 40-year-old with ``person_inputs`` in YEAR."""
    person = {"age": {YEAR: 40}}
    person.update({name: {YEAR: value} for name, value in person_inputs.items()})
    return {
        "people": {"person": person},
        "tax_units": {"tax_unit": {"members": ["person"]}},
        "spm_units": {"spm_unit": {"members": ["person"]}},
        "families": {"family": {"members": ["person"]}},
        "marital_units": {"marital_unit": {"members": ["person"]}},
        "households": {
            "household": {"members": ["person"], "state_code": {YEAR: "CA"}}
        },
    }


# Including employer payroll taxes in income makes the employer revenue
# formulas branch; with it off they return zero without branching.
EMPLOYER_PAYROLL_TAX_IN_INCOME = {
    "gov.contrib.crfb.tax_employer_payroll_tax.in_effect": {
        "2020-01-01.2100-12-31": True
    },
    "gov.contrib.crfb.tax_employer_payroll_tax.percentage": {
        "2020-01-01.2100-12-31": 1.0
    },
}


class FailureInsideTheBranch(Exception):
    """Raised by a test from a step a formula takes inside its branch."""


def fail_inside_the_branch(*arguments, **keyword_arguments):
    raise FailureInsideTheBranch()


# Each case: the household, the parameter changes it is simulated under, for
# each formula the name it gives the branch it creates, and a step each of
# those formulas takes inside its branch (an object and the attribute a test
# replaces with ``fail_inside_the_branch``).
CASES = [
    pytest.param(
        one_person_household(employment_income=50_000, long_term_capital_gains=20_000),
        None,
        {
            "marginal_tax_rate": "mtr_for_adult_1",
            "marginal_tax_rate_on_capital_gains": "adult_1_cg_rise",
        },
        (marginal_tax_rate_helpers, "drop_inherited_values"),
        id="current law",
    ),
    pytest.param(
        one_person_household(employment_income=50_000),
        EMPLOYER_PAYROLL_TAX_IN_INCOME,
        {
            "employer_ss_tax_income_tax_revenue": "without_employer_ss",
            "employer_medicare_tax_income_tax_revenue": "without_employer_medicare",
        },
        (TaxBenefitSystem, "neutralize_variable"),
        id="employer payroll tax in income",
    ),
]


def build_simulation(situation, parameter_changes):
    if parameter_changes is None:
        return Simulation(situation=situation)
    reform = Reform.from_dict(parameter_changes, country_id="us")
    return Simulation(situation=situation, reform=reform)


@pytest.fixture
def temporary_branch_names(monkeypatch):
    """Record the name of every branch opened with ``temporary_branch``."""
    names = []
    core_temporary_branch = CoreSimulation.temporary_branch

    @contextmanager
    def recording_temporary_branch(self, name="branch", clone_system=False):
        names.append(name)
        with core_temporary_branch(self, name, clone_system) as branch:
            yield branch

    monkeypatch.setattr(CoreSimulation, "temporary_branch", recording_temporary_branch)
    return names


@pytest.mark.parametrize(
    "situation, parameter_changes, branch_name_of_variable, step_inside_the_branch",
    CASES,
)
def test_formulas_give_their_plain_values_on_a_read_only_simulation(
    temporary_branch_names,
    situation,
    parameter_changes,
    branch_name_of_variable,
    step_inside_the_branch,
):
    plain = build_simulation(situation, parameter_changes)
    plain_values = {
        variable: plain.calculate(variable, YEAR)
        for variable in branch_name_of_variable
    }
    for variable, branch_name in branch_name_of_variable.items():
        # A zero would also come from a formula that returned before branching.
        assert np.all(plain_values[variable] != 0), variable
        # A simulation that keeps its branches holds none after the formula.
        assert branch_name not in plain.branches, variable
        # The formula opened its branch with temporary_branch.
        assert branch_name in temporary_branch_names, variable

    read_only = build_simulation(situation, parameter_changes)
    registered_before = dict(read_only.branches)
    read_only.make_read_only()
    for variable in branch_name_of_variable:
        np.testing.assert_array_equal(
            read_only.calculate(variable, YEAR),
            plain_values[variable],
            err_msg=variable,
        )
    assert read_only.branches == registered_before


@pytest.mark.parametrize(
    "situation, parameter_changes, branch_name_of_variable, step_inside_the_branch",
    CASES,
)
def test_formulas_remove_their_branch_when_its_calculation_raises(
    monkeypatch,
    temporary_branch_names,
    situation,
    parameter_changes,
    branch_name_of_variable,
    step_inside_the_branch,
):
    simulation = build_simulation(situation, parameter_changes)
    # Calculate what the formulas read before branching, so the replaced step
    # can only be reached inside a formula's branch.
    for name in ("household_net_income", "income_tax"):
        simulation.calculate(name, YEAR)
    owner, attribute = step_inside_the_branch
    monkeypatch.setattr(owner, attribute, fail_inside_the_branch)
    for variable, branch_name in branch_name_of_variable.items():
        with pytest.raises(FailureInsideTheBranch):
            simulation.calculate(variable, YEAR)
        # The failure came from inside the formula's branch.
        assert branch_name in temporary_branch_names, variable
        assert branch_name not in simulation.branches, variable


@pytest.mark.parametrize(
    "situation, parameter_changes, branch_name_of_variable, step_inside_the_branch",
    CASES,
)
def test_formulas_refuse_to_calculate_in_a_branch_with_their_branch_name(
    situation, parameter_changes, branch_name_of_variable, step_inside_the_branch
):
    """In a branch with the name a formula gives its branch, it changes nothing.

    There ``get_branch`` returns the simulation being calculated, so raising
    its inputs or neutralizing variables in its system would change that
    simulation, and its result would be wrong.
    """
    simulation = build_simulation(situation, parameter_changes)
    for variable, branch_name in branch_name_of_variable.items():
        branch = simulation.get_branch(branch_name)
        system = branch.tax_benefit_system
        neutralized_before = {
            name
            for name, definition in system.variables.items()
            if definition.is_neutralized
        }
        inputs_before = {
            name: branch.calculate(name, YEAR).copy()
            for name in ("employment_income_before_lsr", "long_term_capital_gains")
        }
        with pytest.raises(ValueError, match=branch_name):
            branch.calculate(variable, YEAR)
        neutralized_after = {
            name
            for name, definition in system.variables.items()
            if definition.is_neutralized
        }
        assert neutralized_after == neutralized_before, variable
        for name, value in inputs_before.items():
            np.testing.assert_array_equal(
                branch.calculate(name, YEAR), value, err_msg=f"{variable}: {name}"
            )


@pytest.mark.parametrize(
    "variable, branch_name",
    [
        ("employer_ss_tax_income_tax_revenue", "without_employer_ss"),
        ("employer_medicare_tax_income_tax_revenue", "without_employer_medicare"),
    ],
)
def test_employer_revenues_drop_their_branchs_calculated_values(
    monkeypatch, variable, branch_name
):
    """The branch neutralizes a variable in its own copy of the system, so it
    must recalculate everything but its inputs: core's drop_computed_arrays,
    which keeps exactly the values stored with set_input."""
    simulation = build_simulation(
        one_person_household(employment_income=50_000), EMPLOYER_PAYROLL_TAX_IN_INCOME
    )
    dropped_in = []
    core_drop_computed_arrays = CoreSimulation.drop_computed_arrays

    def recording_drop_computed_arrays(self):
        dropped_in.append(self.branch_name)
        return core_drop_computed_arrays(self)

    monkeypatch.setattr(
        CoreSimulation, "drop_computed_arrays", recording_drop_computed_arrays
    )
    assert simulation.calculate(variable, YEAR)[0] > 0
    assert dropped_in == [branch_name]
