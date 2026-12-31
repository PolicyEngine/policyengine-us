"""Cross-household consistency and calculation order require the simulation API."""

from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters.helpers import load_parameter_file

from policyengine_us import Simulation


def test_buy_in_start():
    # CMS Appendix 1.D, footnote 54 dates the list to January 1, 2024.
    path = (
        Path(__file__).resolve().parents[2]
        / "parameters/gov/hhs/medicare/part_b/buy_in/covers_all_medicaid_groups.yaml"
    )
    states = load_parameter_file(str(path), "covers_all_medicaid_groups")
    for code, rule in states.children.items():
        assert not rule("2023-12-31")
        assert rule("2024-01-01") == (
            code
            in "AL AK AZ AR CA CO DE DC FL GA HI IN IA KS MD MI MS NV NJ NM NC OH OR SC UT VA WA WY GU MP VI".split()
        )


def test_msp_category_matches_standard_premium_coverage():
    # One batch exercises state indexing, including the AK and HI guidelines.
    # Omit Illinois, which keeps coverage in the whole QI band, and Rhode Island,
    # whose higher limits start in February, so that January shows less than the year.
    states = (
        "AL AK AZ AR CA CO CT DE DC FL GA HI ID IN IA KS KY LA ME MD MA MI MN MS "
        "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA SC SD TN TX UT VT VA WA WV WI WY"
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


@pytest.mark.parametrize("year", [2022, 2026, 2027])
def test_part_b_cases_with_workers_and_childcare(year):
    """Run the standalone premium cases together across unrelated households."""
    import yaml

    root = Path(__file__).parents[1] / "policy/baseline/gov/hhs/medicare"
    situations = {
        key: {}
        for key in (
            "people",
            "households",
            "families",
            "spm_units",
            "tax_units",
            "marital_units",
        )
    }
    expected = []

    def add_home(state, people, premium, magi=0, child=False):
        home = str(len(situations["households"]))
        members = []
        for index, inputs in enumerate(people):
            key = f"{home}_{index}"
            members.append(key)
            situations["people"][key] = {
                name: value if isinstance(value, dict) else {str(year): value}
                for name, value in inputs.items()
            }
        for group in ("families", "spm_units", "tax_units", "households"):
            situations[group][home] = {"members": members}
        situations["households"][home]["state_code"] = {str(year): state}
        situations["tax_units"][home]["medicare_irmaa_magi_two_years_prior"] = {
            str(year): magi
        }
        if child:
            for key in members:
                situations["marital_units"][key] = {"members": [key]}
        else:
            situations["marital_units"][home] = {"members": members}
        expected.extend(np.atleast_1d(premium))

    for path in (
        "eligibility/medicaid_part_b_buy_in_all_groups.yaml",
        "savings_programs/category/qi_band_lower_end.yaml",
    ):
        for case in yaml.safe_load((root / path).read_text()):
            inputs = case["input"]
            if case["period"] != year or "medicaid_enrolled" in inputs:
                continue
            due = case["output"]["medicare_part_b_premium"]
            if "people" in inputs:
                add_home(
                    inputs["households"]["home"]["state_code"],
                    list(inputs["people"].values()),
                    due,
                )
            else:
                state = inputs.pop("state_code")
                magi = inputs.pop("medicare_irmaa_magi_two_years_prior", 0)
                add_home(state, [inputs], due, magi)

    for state in ("PA", "IL"):
        add_home(
            state,
            [
                {"age": 36, "employment_income_before_lsr": 25000},
                {"age": 4, "pre_subsidy_childcare_expenses": 6000},
            ],
            [0, 0],
            child=True,
        )
    sim = Simulation(situation=situations)
    actual = sim.calculate("medicare_part_b_premium", str(year))
    np.testing.assert_array_equal(
        np.rint(actual.astype(float) * 100), np.rint(np.array(expected) * 100)
    )


@pytest.mark.parametrize("enrolled", [True, False])
def test_enrollment_input_defaults_other_households_to_main(enrolled):
    year = "2026"
    people = {}
    for name, pension, expenses in (
        ("reported", 24840, 23340),
        ("qi", 20100, 18600),
        ("above", 25300, 23200),
        ("declined", 20100, 18600),
    ):
        people[name] = {
            "age": {year: 70},
            "medicare_quarters_of_coverage": {year: 40},
            "taxable_pension_income": {year: pension},
            "other_medical_expenses": {year: expenses},
        }
    people["reported"]["medicaid_enrolled"] = {year: enrolled}
    people["declined"]["takes_up_medicaid_if_eligible"] = {year: False}
    situation = {"people": people}
    for group in ("households", "families", "spm_units", "tax_units", "marital_units"):
        situation[group] = {key: {"members": [key]} for key in people}
    for home in situation["households"].values():
        home["state_code"] = {year: "GA"}
    actual = Simulation(situation=situation).calculate("medicare_part_b_premium", year)
    np.testing.assert_array_equal(
        np.rint(actual.astype(float) * 100),
        [0 if enrolled else 243480, 0, 243480, 243480],
    )
