"""YAML builds household situations. These checks need a dataset, stored
inputs across years, and branches that can calculate before an input changes.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.model_api import Variable

YEAR = 2025
FLAG = "takes_up_early_head_start_if_eligible"
SWITCH = "gov.simulation.assume_full_early_head_start_take_up_if_missing"
SLOT = 22_519.80  # Georgia's 2025 spending of $93,682,370.01 / 4,160 slots.
FULL = [SLOT, SLOT, 0]
MIXED = [False, True, True]


def dataset_run(year=YEAR, reform=None, **columns):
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
            {"household_id": [1], "state_fips": [13], "household_weight": [1.0]}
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
        ("head_start", [0, 0, 12_826.99]),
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


class TakeUpForToddlers(Reform):
    def apply(self):
        class takes_up_early_head_start_if_eligible(Variable):
            def formula_2025(person, period, parameters):
                return person("age", period) < 3

        self.update_variable(takes_up_early_head_start_if_eligible)


def test_reform_formula_applies_only_when_active():
    simulation = dataset_run(year=YEAR - 1, reform=TakeUpForToddlers)
    check_amount(simulation, [0, 0, 0], YEAR - 1)
    check_amount(simulation, [0, SLOT, 0])


@pytest.mark.parametrize(
    "order",
    [("reform",), ("baseline",), ("reform", "baseline"), ("baseline", "reform")],
)
def test_reform_and_baseline_order(order):
    simulation = dataset_run(reform=TakeUpForToddlers)
    runs = {"reform": simulation, "baseline": simulation.baseline}
    for name in order:
        assert runs[name].is_over_dataset
        check_amount(runs[name], [0, SLOT, 0] if name == "reform" else [0, 0, 0])
