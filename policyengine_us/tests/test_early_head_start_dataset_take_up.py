"""YAML builds household situations. These checks need a dataset, stored
inputs across years, and branches that can calculate before an input changes.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.periods import MONTH, instant
from policyengine_core.reforms import Reform
from policyengine_core.tools.simulation_dumper import (
    dump_simulation,
    restore_simulation,
)
from policyengine_core.variables import get_neutralized_variable

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.model_api import YEAR as ANNUAL
from policyengine_us.model_api import Person, Variable
from policyengine_us.tools.general import has_input_or_carry_over

YEAR = 2025
FLAG = "takes_up_early_head_start_if_eligible"
SWITCH = "gov.simulation.assume_full_early_head_start_take_up_if_missing"
SLOT = 22_519.80  # Georgia's 2025 spending of $93,682,370.01 / 4,160 slots.
PRESCHOOL = 12_826.99  # The four-year-old's regular Head Start amount in Georgia.
FULL = [SLOT, SLOT, 0]
MIXED = [False, True, True]


def dataset_run(year=YEAR, reform=None, household=None, **columns):
    """One eligible pregnant parent, a toddler and a preschooler in Georgia."""
    ids = [1, 2, 3]
    dataset = USSingleYearDataset(
        time_period=year,
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": 1,
                "person_tax_unit_id": 1,
                "person_spm_unit_id": 1,
                "person_family_id": 1,
                "person_marital_unit_id": ids,
                "age": [30, 1, 4],
                "is_pregnant": [True, False, False],
                "is_head_start_income_eligible": True,
                "is_head_start_categorically_eligible": False,
                **columns,
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "state_fips": [13],
                "household_weight": [1.0],
                **(household or {}),
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        family=pd.DataFrame({"family_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": ids}),
    )
    # Leave later years to Core's carry-over, without extending the dataset.
    return Microsimulation(dataset=dataset, dataset_end_year=year, reform=reform)


def check_amount(simulation, expected, year=YEAR):
    actual = simulation.calculate("early_head_start", year)
    np.testing.assert_allclose(np.asarray(actual), expected, atol=0.01)


def test_missing_flag_preserves_household_values_and_dataset_eligibility():
    people = {
        name: {
            "age": {YEAR: age},
            "is_pregnant": {YEAR: name == "parent"},
            "is_head_start_income_eligible": {YEAR: True},
            "is_head_start_categorically_eligible": {YEAR: False},
        }
        for name, age in {"parent": 30, "toddler": 1, "child": 4}.items()
    }
    household = Simulation(
        situation={
            "people": people,
            "households": {
                "household": {"members": list(people), "state_code": {YEAR: "GA"}}
            },
        }
    )
    dataset = dataset_run()
    check_amount(household, FULL)
    check_amount(dataset, [0, 0, 0])
    for name, expected in (
        ("is_early_head_start_eligible", [True, True, False]),
        ("head_start", [0, 0, PRESCHOOL]),
    ):
        values = household.calculate(name, YEAR)
        np.testing.assert_allclose(values, expected, atol=0.01)
        np.testing.assert_array_equal(np.asarray(dataset.calculate(name, YEAR)), values)


@pytest.mark.parametrize(
    "flags, expected",
    [
        ([True] * 3, FULL),
        ([False] * 3, [0, 0, 0]),
        (MIXED, [0, SLOT, 0]),
    ],
)
def test_supplied_column(flags, expected):
    check_amount(dataset_run(**{FLAG: flags}), expected)


def test_carry_forward():
    simulation = dataset_run(year=YEAR - 1, **{FLAG: MIXED})
    np.testing.assert_array_equal(np.asarray(simulation.calculate(FLAG, YEAR)), MIXED)
    inputs = simulation.get_holder(FLAG).get_input_periods(simulation.branch_name)
    assert [period.start.year for period in inputs] == [YEAR - 1]
    check_amount(simulation, [0, SLOT, 0])


def test_future_input_does_not_apply():
    simulation = dataset_run()
    simulation.set_input(FLAG, YEAR + 1, np.ones(3, dtype=bool))
    check_amount(simulation, [0, 0, 0])


def test_switch_assumes_full_take_up_only_when_missing():
    reform = {SWITCH: {"2025-01-01.2025-12-31": True}}
    check_amount(dataset_run(reform=reform), FULL)
    check_amount(dataset_run(reform=reform, **{FLAG: MIXED}), [0, SLOT, 0])


def test_supplied_amount_wins():
    amounts = [100, 200, 300]
    check_amount(dataset_run(early_head_start=amounts), amounts)


def test_set_input_after_calculation():
    simulation = dataset_run()
    check_amount(simulation, [0, 0, 0])
    simulation.set_input(FLAG, YEAR, np.array(MIXED))
    # Core invalidates dependents automatically only on branches.
    simulation.drop_computed_arrays()
    check_amount(simulation, [0, SLOT, 0])


def test_cached_default_is_not_input():
    branch = dataset_run().get_branch("default_take_up")
    assert branch.calculate(FLAG, YEAR).all()
    assert branch.get_array(FLAG, YEAR) is not None
    check_amount(branch, [0, 0, 0])


def test_branch_set_input_invalidates_missing_take_up():
    parent = dataset_run()
    branch = parent.get_branch("take_up")
    check_amount(branch, [0, 0, 0])
    branch.set_input(FLAG, YEAR, np.array(MIXED))
    check_amount(branch, [0, SLOT, 0])
    check_amount(parent, [0, 0, 0])


def test_restored_dataset_keeps_missing_take_up(tmp_path):
    simulation = dataset_run()
    check_amount(simulation, [0, 0, 0])
    directory = str(tmp_path / "dump")
    dump_simulation(simulation, directory)
    restored = restore_simulation(directory, simulation.tax_benefit_system)
    restored.drop_computed_arrays()
    check_amount(restored, [0, 0, 0])


def test_neutralized_flag_is_not_input(monkeypatch):
    simulation = dataset_run(**{FLAG: MIXED})
    assert has_input_or_carry_over(simulation, FLAG, YEAR)
    assert has_input_or_carry_over(simulation, FLAG, YEAR + 1)
    # Restore the variable afterward, since simulations can share a system.
    variables = simulation.tax_benefit_system.variables
    monkeypatch.setitem(variables, FLAG, get_neutralized_variable(variables[FLAG]))
    assert not has_input_or_carry_over(simulation, FLAG, YEAR)


@pytest.mark.parametrize(
    "columns, expected",
    [({}, PRESCHOOL), ({FLAG: [True] * 3}, 2 * SLOT + PRESCHOOL)],
)
def test_household_total(columns, expected):
    switch = "gov.simulation.include_head_start_benefits_in_net_income"
    reform = {switch: {"2025-01-01.2025-12-31": True}}
    total = dataset_run(reform=reform, **columns).calculate(
        "household_head_start_benefits", YEAR
    )
    np.testing.assert_allclose(np.asarray(total), [expected], atol=0.03)


@pytest.mark.parametrize("columns, expected", [({}, False), ({FLAG: [True] * 3}, True)])
def test_tribal_care_discount(columns, expected):
    # Early Head Start is this household's only qualifying program.
    simulation = dataset_run(
        household={"state_fips": [6], "is_on_tribal_land": [True]},
        employment_income=[500_000, 0, 0],
        head_start=[0, 0, 0],
        **columns,
    )
    eligible = simulation.calculate("ca_care_categorically_eligible", YEAR)
    np.testing.assert_array_equal(np.asarray(eligible), [expected])


class takes_up_early_head_start_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether an eligible person takes up Early Head Start"
    definition_period = ANNUAL
    default_value = True

    def formula(person, period, parameters):
        return person("age", period) < 3


class TakeUpForToddlers(Reform):
    """Give the flag a formula, as a reform that models enrollment would."""

    def apply(self):
        self.update_variable(takes_up_early_head_start_if_eligible)


class TakeUpForToddlersOnDatasets(TakeUpForToddlers):
    """Also turn on the switch that a dataset run needs to use it."""

    def apply(self):
        # The model calls this with a tax system as self, so super() can't work.
        TakeUpForToddlers.apply(self)
        self.modify_parameters(turn_switch_on)


def turn_switch_on(parameters):
    switch = parameters.gov.simulation.assume_full_early_head_start_take_up_if_missing
    switch.update(start=instant("2025-01-01"), stop=instant("2025-12-31"), value=True)
    return parameters


@pytest.mark.parametrize(
    "order",
    [("reform",), ("baseline",), ("reform", "baseline"), ("baseline", "reform")],
)
def test_reform_formula_applies_with_the_switch(order):
    simulation = dataset_run(reform=TakeUpForToddlersOnDatasets)
    runs = {"reform": simulation, "baseline": simulation.baseline}
    for name in order:
        assert runs[name].is_over_dataset
        check_amount(runs[name], [0, SLOT, 0] if name == "reform" else [0, 0, 0])


def test_reform_formula_alone_does_not_replace_missing_data():
    check_amount(dataset_run(reform=TakeUpForToddlers), [0, 0, 0])


def test_reform_formula_takes_priority_over_earlier_flag():
    simulation = dataset_run(
        year=YEAR - 1, reform=TakeUpForToddlers, **{FLAG: [False] * 3}
    )
    np.testing.assert_array_equal(
        np.asarray(simulation.calculate(FLAG, YEAR)), [False, True, False]
    )
    check_amount(simulation, [0, 0, 0])
    check_amount(simulation.baseline, [0, 0, 0])


def test_exact_flag_takes_priority_over_reform_formula():
    simulation = dataset_run(reform=TakeUpForToddlers, **{FLAG: [True, False, False]})
    check_amount(simulation, [SLOT, 0, 0])


@pytest.mark.parametrize(
    "reform, initial, expected",
    [
        (TakeUpForToddlers, [0, 0, 0], [0, 0, 0]),
        (TakeUpForToddlersOnDatasets, [0, SLOT, 0], [0, SLOT, 0]),
        (None, [0, 0, 0], [0, SLOT, 0]),
    ],
)
def test_branch_earlier_flag_in_both_read_orders(reform, initial, expected):
    parent = dataset_run(reform=reform)
    input_first = parent.get_branch("input_first")
    read_first = parent.get_branch("read_first")
    check_amount(read_first, initial)
    for branch in (input_first, read_first):
        branch.set_input(FLAG, YEAR - 1, np.array([False, True, False]))
        check_amount(branch, expected)


class MonthlyTakeUp(Reform):
    def apply(self):
        class takes_up_early_head_start_if_eligible(Variable):
            definition_period = MONTH

        self.update_variable(takes_up_early_head_start_if_eligible)


@pytest.mark.parametrize("month", ["2025-12", "2025-11"])
def test_monthly_flag_for_december_or_carried_into_december(month):
    simulation = dataset_run(reform=MonthlyTakeUp)
    simulation.set_input(FLAG, month, np.array([False, True, False]))
    check_amount(simulation, [0, SLOT, 0])
