"""Cross-household consistency and calculation order require the simulation API."""

from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters.helpers import load_parameter_file

from policyengine_us import Simulation


def test_buy_in_start():
    # The model's SSI and medically needy state tables start after 1998.
    path = (
        Path(__file__).resolve().parents[2]
        / "parameters/gov/hhs/medicare/part_b/buy_in/covers_all_medicaid_groups.yaml"
    )
    states = load_parameter_file(str(path), "covers_all_medicaid_groups")
    for code, rule in states.children.items():
        assert not rule("1997-12-31")
        assert rule("1998-01-01") == (
            code
            in "AL AK AZ AR CA CO DE DC FL GA HI IN IA KS MD MI MS NV NJ NM NC OH OR SC UT VA WA WY GU MP VI".split()
        )


def test_msp_category_matches_standard_premium_coverage():
    # One batch exercises state indexing, including the AK and HI guidelines.
    # Omit the four states with provisional higher-limit treatment.
    states = (
        "AL AK AZ AR CA CO DE DC FL GA HI ID IL IN IA KS KY LA MD MI MN MS MO "
        "MT NE NV NH NJ NM NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY"
    ).split()
    year = "2026"
    people = {}
    households = {}
    for state in states:
        guideline = {"AK": 19_950, "HI": 18_360}.get(state, 15_960)
        for percent in (90, 100, 110, 119, 121, 130, 134, 136, 150):
            for expenses in (0, 30_000):
                key = f"{state}_{percent}_{expenses}"
                people[key] = {
                    "age": {year: 67},
                    "medicare_enrolled": {year: True},
                    "medicare_quarters_of_coverage": {year: 40},
                    "taxable_pension_income": {year: guideline * percent / 100 + 240},
                    "other_medical_expenses": {year: expenses},
                }
                households[key] = {"members": [key], "state_code": {year: state}}
    situation = {"people": people, "households": households}
    for group in ("families", "spm_units", "tax_units", "marital_units"):
        situation[group] = {key: {"members": [key]} for key in people}
    sim = Simulation(situation=situation)
    category = sim.calculate("msp_category", "2026-01")
    coverage = sim.calculate("msp_part_b_premium_coverage", year)
    np.testing.assert_array_equal(
        category == category.possible_values.NONE, coverage == 0
    )


def _household(year, shared):
    people = {
        "parent": {"age": {year: 35}, "employment_income": {year: 25_000}},
        "child": {"age": {year: 5}},
        "grandparent": {
            "age": {year: 67},
            "medicare_enrolled": {year: True},
            "medicare_quarters_of_coverage": {year: 40},
            "taxable_pension_income": {year: 16_500 if year == "2020" else 20_400},
            "other_medical_expenses": {year: 16_000},
        },
    }
    units = {"parent": {"members": ["parent", "child"]}}
    if shared:
        units["parent"]["members"].append("grandparent")
    else:
        units["grandparent"] = {"members": ["grandparent"]}
    return {
        "people": people,
        "households": {"home": {"members": list(people), "state_code": {year: "PA"}}},
        "tax_units": units,
        "marital_units": {key: {"members": [key]} for key in people},
        "families": {"family": {"members": list(people)}},
        "spm_units": {"unit": {"members": list(people)}},
    }


@pytest.mark.parametrize("year", ["2020", "2026", "2027"])
@pytest.mark.parametrize("shared", [False, True])
def test_part_b_calculation_order(year, shared):
    outputs = (
        "medicare_part_b_premium",
        "medicaid_category",
        "medicaid_enrolled",
        "refundable_ctc",
        "income_tax",
        "snap",
        "msp_category",
    )
    expected = {}
    for first in outputs:
        sim = Simulation(situation=_household(year, shared))
        for name in dict.fromkeys((first, *outputs)):
            period = f"{year}-01" if name in ("snap", "msp_category") else year
            value = sim.calculate(name, period)
            if name in expected:
                np.testing.assert_array_equal(
                    value, expected[name], err_msg=f"{first} first, {name}"
                )
            else:
                expected[name] = value.copy()
