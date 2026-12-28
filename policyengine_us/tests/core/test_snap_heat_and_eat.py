"""Check the legal-day boundary that monthly policy YAML cannot express."""

from pathlib import Path

# YAML cases cannot build a simulation from a dataset or vary its cache history.
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.parameters import load_parameter_file
from policyengine_core.reforms import Reform

from policyengine_us import Simulation

BILLS = [
    "pre_subsidy_electricity_expense",
    "gas_expense",
    "bottled_gas_expense",
    "fuel_oil_expense",
    "wood_expense",
    "coal_expense",
    "other_heating_fuel_expense",
]


def test_heat_and_eat_requirement_takes_effect_on_enactment_date():
    requirement = load_parameter_file(
        str(
            Path(__file__).resolve().parents[2]
            / "parameters/gov/usda/snap/income/deductions/utility"
            / "heat_and_eat_requires_elderly_disabled.yaml"
        )
    )
    assert requirement("2025-07-03") is False
    assert requirement("2025-07-04") is True


class NoChange(Reform):
    def apply(self):
        pass


def dataset(year=2026, state=6, **expenses):
    # Three single-person households, the last with an elderly member.
    columns = {
        f"{entity}_id": [0, 1, 2]
        for entity in (
            "person",
            "household",
            "tax_unit",
            "spm_unit",
            "family",
            "marital_unit",
        )
    }
    columns.update(
        {
            f"age__{year}": [40, 40, 75],
            f"state_fips__{year}": [state] * 3,
            f"household_weight__{year}": [1] * 3,
        }
    )
    columns.update({f"{name}__{year}": values for name, values in expenses.items()})
    return Dataset.from_dataframe(pd.DataFrame(columns), time_period=year)


def allowances(simulation, month="2026-04"):
    return (
        simulation.calculate("snap_utility_allowance_type", month)
        .decode_to_str()
        .tolist()
    )


@pytest.mark.parametrize(
    "year, state, expected",
    [
        (2026, 6, "SUA"),
        (2024, 6, "SUA"),
        (2024, 48, "NONE"),
        (2026, 48, "NONE"),
    ],
)
def test_missing_costs(year, state, expected):
    sim = Simulation(dataset=dataset(year, state))
    assert allowances(sim, f"{year}-01") == [expected] * 3


@pytest.mark.parametrize(
    "column, values, expected",
    [
        ("heating_cooling_expense", [0, 0, 0], ["NONE", "NONE"]),
        ("heating_cooling_expense", [100, 0, 0], ["SUA", "NONE"]),
        ("has_heating_cooling_expense", [True, False, False], ["SUA", "NONE"]),
        ("heating_type", ["UNSPECIFIED"] * 3, ["NONE", "NONE"]),
        ("heating_expense", [0] * 3, ["NONE", "NONE"]),
        ("has_heating_expense", [False] * 3, ["NONE", "NONE"]),
        ("has_cooling_expense", [False] * 3, ["NONE", "NONE"]),
        ("pre_subsidy_electricity_expense", [100] * 3, ["SUA", "SUA"]),
        # Utilities in the rent and no bill show no heating or cooling cost.
        ("tenant_pays_utilities", [False, True, False], ["NONE", "SUA"]),
        # Each of these alone leaves a heating or a cooling cost open.
        ("pre_subsidy_electricity_expense", [0, 100, 0], ["SUA", "SUA"]),
        ("heat_expense_included_in_rent", [True, False, True], ["SUA", "SUA"]),
        ("utilities_included_in_rent", [True, False, True], ["SUA", "SUA"]),
    ],
)
def test_supplied_columns(column, values, expected):
    sim = Simulation(dataset=dataset(**{column: values}))
    assert allowances(sim) == expected + ["SUA"]


@pytest.mark.parametrize(
    "costs, expected",
    [
        ({}, "SUA"),
        ({"has_heating_expense": [False] * 3}, "NONE"),
        ({"tenant_pays_utilities": [False] * 3}, "NONE"),
        ({bill: [0] * 3 for bill in BILLS}, "NONE"),
        ({bill: [0] * 3 for bill in BILLS[:-1]}, "SUA"),
        ({"has_heating_expense": [True] * 3}, "SUA"),
    ],
)
def test_extracted_household_matches_its_data_file(costs, expected):
    sim = Simulation(dataset=dataset(**costs))
    extracted = Simulation(situation=sim.extract_person(0))
    assert allowances(extracted) == allowances(sim)[:1] == [expected]


def test_input_set_after_loading():
    sim = Simulation(dataset=dataset())
    sim.set_input("has_heating_expense", 2027, [False] * 3)
    branch = sim.get_branch("child")
    assert allowances(branch) == allowances(sim) == ["NONE", "NONE", "SUA"]


@pytest.mark.parametrize("expenses_first", [False, True])
def test_calculation_order(expenses_first):
    sim = Simulation(dataset=dataset(), reform=NoChange)
    branch = sim.get_branch("child")
    sample = sim.get_branch("sample")
    sample.subsample(n=2, seed=0)
    arms = [sim.baseline, sim, branch, sample]
    if expenses_first:
        arms.reverse()
    for arm in arms:
        if expenses_first:
            arm.calculate("has_heating_expense", 2026)
            arm.calculate("has_heating_cooling_expense", 2026)
        expected = ["SUA"] * (2 if arm is sample else 3)
        assert allowances(arm) == expected
        assert allowances(arm, "2026-02") == expected


def test_typed_households():
    ages = {"adult": 40, "elder": 75}
    situation = {
        "people": {name: {"age": {2025: age, 2026: age}} for name, age in ages.items()},
        "households": {
            name: {"members": [name], "state_fips": {2025: 6, 2026: 6}} for name in ages
        },
    }
    for group in ("families", "marital_units", "tax_units", "spm_units"):
        situation[group] = {name: {"members": [name]} for name in ages}
    sim = Simulation(situation=situation)
    assert allowances(sim, "2025-07") == ["SUA", "SUA"]
    assert allowances(sim, "2025-08") == ["NONE", "SUA"]
    assert allowances(sim) == ["NONE", "SUA"]
