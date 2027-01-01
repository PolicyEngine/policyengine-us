"""Dataset county codes can outlive the state they were recorded in."""

import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.reforms import Reform

from policyengine_us import Microsimulation, Simulation
from policyengine_us.tests.microsimulation.test_county_from_dataset import (
    YEAR,
    _dataset_with_county_fips,
)


def _flat_dataset(code, **states):
    columns = {
        f"{entity}_id": [1]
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
        age__2024=40, household_weight__2024=1.0, county_fips__2024=code, **states
    )
    return Dataset.from_dataframe(pd.DataFrame(columns), time_period=YEAR)


def test_county_and_local_rules_use_the_households_state():
    codes = ["06037", "36047", "36047", "36047", "36059", "", "06999", "99999"]
    states = [28, 28, 6, 36, 36, 36, 6, 28]
    sim = Microsimulation(dataset=_dataset_with_county_fips(codes, states))
    assert sim.calculate("county_str", YEAR).tolist() == [
        "ADAMS_COUNTY_MS",
        "ADAMS_COUNTY_MS",
        "ALAMEDA_COUNTY_CA",
        "KINGS_COUNTY_NY",
        "NASSAU_COUNTY_NY",
        "ALBANY_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
        "ADAMS_COUNTY_MS",
    ]
    assert sim.calculate("county_fips", YEAR).tolist() == codes
    assert not sim.calculate("in_la", YEAR).any()
    assert sim.calculate("in_nyc", YEAR).tolist() == [
        False,
        False,
        False,
        True,
        False,
        False,
        False,
        False,
    ]
    # The $100,000 earner in Mississippi owes no NYC resident tax.
    assert sim.calculate("nyc_income_tax", YEAR).iloc[1] == 0.0000
    assert sim.calculate("in_ny_mctd_zone_2", YEAR).iloc[4]
    # Alameda as a fallback is not evidence of residence.
    assert not sim.calculate("in_ala", YEAR).iloc[2]


@pytest.mark.parametrize(
    "code, states, expected",
    [
        ("36061", {}, "NEW_YORK_COUNTY_NY"),
        ("06037", {"state_code__2024": "MS"}, "ADAMS_COUNTY_MS"),
        ("06037", {"state_name__2024": "MS"}, "ADAMS_COUNTY_MS"),
        ("06037", {"state_code_str__2024": "MS"}, "ADAMS_COUNTY_MS"),
        (
            "06037",
            {"state_code__2024": "CA", "state_fips__2024": 28},
            "LOS_ANGELES_COUNTY_CA",
        ),
    ],
)
def test_state_inputs_and_precedence(code, states, expected):
    sim = Microsimulation(dataset=_flat_dataset(code, **states))
    assert sim.calculate("county_str", YEAR).tolist() == [expected]


def test_los_angeles_code_in_every_state_and_dc():
    states = [i for i in range(1, 57) if i not in (3, 7, 14, 43, 52)]
    ca = states.index(6)
    coded = Microsimulation(dataset=_dataset_with_county_fips(["06037"] * 51, states))
    blank = Microsimulation(dataset=_dataset_with_county_fips([""] * 51, states))
    for variable, los_angeles in (
        ("county_str", "LOS_ANGELES_COUNTY_CA"),
        ("in_nyc", False),
        ("in_la", True),
        ("medicaid_rating_area", 1),
        ("slcsp_rating_area_default", 16),
    ):
        expected = blank.calculate(variable, YEAR).tolist()
        expected[ca] = los_angeles
        assert coded.calculate(variable, YEAR).tolist() == expected


@pytest.mark.parametrize("reverse", [False, True])
def test_other_households_code_does_not_change_county(reverse):
    order = slice(None, None, -1 if reverse else 1)
    for codes, expected in (
        (["06037", "06037"], ["ADAMS_COUNTY_MS", "LOS_ANGELES_COUNTY_CA"]),
        (["06037", ""], ["ADAMS_COUNTY_MS", "ALAMEDA_COUNTY_CA"]),
        (["28049", "06037"], ["HINDS_COUNTY_MS", "LOS_ANGELES_COUNTY_CA"]),
    ):
        dataset = _dataset_with_county_fips(codes[order], [28, 6][order])
        sim = Microsimulation(dataset=dataset)
        assert sim.calculate("county_str", YEAR).tolist() == expected[order]


def test_matching_codes_need_no_fallback():
    sim = Microsimulation(
        dataset=_dataset_with_county_fips(["36047", "06037", "36059"])
    )
    sim.trace = True
    assert sim.calculate("county_str", YEAR).tolist() == [
        "KINGS_COUNTY_NY",
        "LOS_ANGELES_COUNTY_CA",
        "NASSAU_COUNTY_NY",
    ]
    assert sim.tracer.get_nb_requests("first_county_in_state") == 0


class NoChange(Reform):
    def apply(self):
        pass


def test_reform_and_baseline_agree():
    dataset = _dataset_with_county_fips(["06037", "06037"], [28, 6])
    sim = Microsimulation(dataset=dataset, reform=NoChange)
    for arm in (sim, sim.baseline):
        assert arm.calculate("county_str", YEAR).tolist() == [
            "ADAMS_COUNTY_MS",
            "LOS_ANGELES_COUNTY_CA",
        ]


@pytest.mark.parametrize("branch_first", [False, True])
def test_carried_code_uses_each_years_state_in_both_branches(branch_first):
    sim = Microsimulation(
        dataset=_flat_dataset(
            "36047", state_fips__2024=36, state_fips__2025=28, state_fips__2026=36
        )
    )
    branch = sim.get_branch("comparison")
    arms = (branch, sim) if branch_first else (sim, branch)
    expected = {
        2024: "KINGS_COUNTY_NY",
        2025: "ADAMS_COUNTY_MS",
        2026: "KINGS_COUNTY_NY",
    }
    for year in reversed(expected) if branch_first else expected:
        for arm in arms:
            assert arm.calculate("county_str", year).tolist() == [expected[year]]


def test_situation_keeps_its_county_code():
    sim = Simulation(
        situation={
            "people": {"p": {"age": {"2024": 40}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2024": "CA"},
                    "county_fips": {"2024": "36047"},
                }
            },
        }
    )
    sim.trace = True
    assert sim.calculate("county_str", YEAR).tolist() == ["KINGS_COUNTY_NY"]
    assert sim.tracer.get_nb_requests("first_county_in_state") == 0


@pytest.mark.parametrize(
    "states, year",
    [
        ({"state_fips__2025": 28}, 2024),
        ({"state_code__2024": "NY"}, 2026),
        ({"state_name__2024": "NY"}, 2026),
        ({"state_code_str__2024": "NY"}, 2026),
        ({"state_fips__2023": 34}, 2024),
    ],
)
def test_state_of_another_year_keeps_the_county(states, year):
    sim = Microsimulation(dataset=_flat_dataset("36081", **states))
    assert sim.calculate("county_str", year).tolist() == ["QUEENS_COUNTY_NY"]


def _two_filers(codes, **states):
    """Two single filers of 23 with $7,800 of wages, each in a home of their own."""
    columns = {
        f"{entity}_id": [1, 2]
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
        age__2024=23,
        employment_income__2024=7_800.0,
        household_weight__2024=1.0,
        county_fips__2024=codes,
        **states,
    )
    return Microsimulation(
        dataset=Dataset.from_dataframe(pd.DataFrame(columns), time_period=YEAR)
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "state, county, credit",
    [("NY", "QUEENS_COUNTY_NY", 63), ("MS", "ADAMS_COUNTY_MS", 0)],
)
def test_blank_state_string_keeps_the_county(state, county, credit, reverse):
    order = slice(None, None, -1 if reverse else 1)
    sim = _two_filers(["36081", "36081"], state_code_str__2024=[state, ""][order])
    counties = sim.calculate("county_str", YEAR).tolist()
    assert counties == [county, "QUEENS_COUNTY_NY"][order]
    # A single filer in New York City gets $63 (Form IT-201, line 69, Table 1).
    credits = sim.calculate("nyc_school_tax_credit_fixed_amount", YEAR).tolist()
    assert credits == [credit, 63][order]


@pytest.mark.parametrize("reverse", [False, True])
def test_state_fips_without_a_state_name_keeps_the_county(reverse):
    # No state's name can be read while one row holds Guam's code, 66.
    order = slice(None, None, -1 if reverse else 1)
    sim = _two_filers(["36081", "66010"][order], state_fips__2024=[36, 66][order])
    counties = sim.calculate("county_str", YEAR).tolist()
    assert counties == ["QUEENS_COUNTY_NY", "GUAM_GU"][order]


def test_county_code_from_before_a_move_to_puerto_rico():
    sim = Microsimulation(dataset=_flat_dataset("36081", state_fips__2024=72))
    assert sim.calculate("county_str", YEAR).tolist() == ["ADJUNTAS_MUNICIPIO_PR"]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("code", [3, 7, 14, 43, 52])
def test_state_fips_that_no_state_has_keeps_the_county(code, reverse):
    # The county can be read beside such a code, though the state's name can't.
    order = slice(None, None, -1 if reverse else 1)
    sim = _two_filers(["36081", "28049"][order], state_fips__2024=[code, 28][order])
    counties = sim.calculate("county_str", YEAR).tolist()
    assert counties == ["QUEENS_COUNTY_NY", "HINDS_COUNTY_MS"][order]


@pytest.mark.parametrize("code", [3, 7, 14, 43, 52])
def test_state_fips_that_no_state_has_gives_no_city_credit_elsewhere(code):
    # Only New York City residents get the credit (Form IT-201, line 69).
    sim = Microsimulation(dataset=_flat_dataset("28049", state_fips__2024=code))
    assert sim.calculate("nyc_school_tax_credit_fixed_amount", YEAR).tolist() == [0]
