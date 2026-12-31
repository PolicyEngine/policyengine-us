"""entered_county_str returns the county a household entered, or UNKNOWN."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_us import Simulation
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)

YEAR = 2026
ALAMEDA = "ALAMEDA_COUNTY_CA"
LAKE = "LAKE_COUNTY_IN"

# Each household's inputs and the county they name.
HOUSEHOLDS = {
    "name": ({"state_code": "CA", "county": ALAMEDA}, ALAMEDA),
    "string": ({"state_code": "CA", "county_str": ALAMEDA}, ALAMEDA),
    "fips": ({"state_code": "CA", "county_fips": "06001"}, ALAMEDA),
    "unknown_string_and_fips": (
        {"state_code": "IN", "county_str": "UNKNOWN", "county_fips": "18089"},
        LAKE,
    ),
    "unknown_string_and_name": (
        {"state_code": "IN", "county_str": "UNKNOWN", "county": LAKE},
        LAKE,
    ),
    "misspelled_string_and_fips": (
        {"state_code": "CA", "county_str": "FRESNO_CA", "county_fips": "06019"},
        "FRESNO_COUNTY_CA",
    ),
    "string_outranks_name_and_fips": (
        {
            "state_code": "CA",
            "county_str": "KINGS_COUNTY_CA",
            "county": ALAMEDA,
            "county_fips": "06019",
        },
        "KINGS_COUNTY_CA",
    ),
    "name_outranks_fips": (
        {"state_code": "CA", "county": ALAMEDA, "county_fips": "06019"},
        ALAMEDA,
    ),
    "fips_in_state_and_name_elsewhere": (
        {"state_code": "CA", "county": "CLARK_COUNTY_NV", "county_fips": "06001"},
        ALAMEDA,
    ),
    "nothing": ({"state_code": "CA"}, "UNKNOWN"),
    "new_mexico": ({"state_code": "NM"}, "UNKNOWN"),
    "unknown_name": ({"state_code": "CA", "county": "UNKNOWN"}, "UNKNOWN"),
    "misspelled_string": ({"state_code": "CA", "county_str": "FRESNO_CA"}, "UNKNOWN"),
    "blank_fips": ({"state_code": "CA", "county_fips": ""}, "UNKNOWN"),
    "invalid_fips": ({"state_code": "CA", "county_fips": "06999"}, "UNKNOWN"),
    "fips_elsewhere": ({"state_code": "CA", "county_fips": "18089"}, "UNKNOWN"),
}
EXPECTED = [county for _, county in HOUSEHOLDS.values()]


def simulate(*names):
    units = {name: {"members": [name]} for name in names}
    return Simulation(
        situation={
            "people": {name: {"age": {YEAR: 4}} for name in names},
            "tax_units": units,
            "spm_units": units,
            "families": units,
            "marital_units": units,
            "households": {
                name: {
                    "members": [name],
                    **{
                        key: {YEAR: value} for key, value in HOUSEHOLDS[name][0].items()
                    },
                }
                for name in names
            },
        }
    )


def entered(simulation, when=YEAR):
    return entered_county_str(
        simulation.populations["household"], period(when)
    ).tolist()


@pytest.mark.parametrize("when", [YEAR, f"{YEAR}-03"])
def test_households_together(when):
    assert entered(simulate(*HOUSEHOLDS), when) == EXPECTED


@pytest.mark.parametrize("name", HOUSEHOLDS)
def test_each_household_alone(name):
    assert entered(simulate(name)) == [HOUSEHOLDS[name][1]]


def test_a_branch_reads_the_same_counties():
    branch = simulate(*HOUSEHOLDS).get_branch("other")
    assert entered(branch) == EXPECTED


def test_a_calculated_county_is_not_an_entered_one():
    simulation = simulate("nothing")
    # The county formula gives California's alphabetically first county.
    assert simulation.calculate("county_str", YEAR).tolist() == [ALAMEDA]
    assert entered(simulation) == ["UNKNOWN"]


def test_a_string_stored_as_bytes():
    simulation = simulate("new_mexico")
    name = "DOÑA_ANA_COUNTY_NM"
    stored = np.array([name.encode("utf-8")], dtype=object)
    simulation.set_input("county_str", YEAR, stored)
    assert entered(simulation) == [name]


def test_bytes_that_are_not_utf_8_name_no_county():
    simulation = simulate("new_mexico")
    stored = np.array(["DOÑA_ANA_COUNTY_NM".encode("latin-1")], dtype=object)
    simulation.set_input("county_str", YEAR, stored)
    assert entered(simulation) == ["UNKNOWN"]


@pytest.mark.parametrize("when", [YEAR, f"{YEAR}-03"])
def test_each_person_reads_their_household(when):
    # Child care ceilings ask for each child, so a home can count several times.
    people = {name: {"age": {YEAR: 4}} for name in "abcd"}
    units = {"first": {"members": ["a", "b", "c"]}, "second": {"members": ["d"]}}
    simulation = Simulation(
        situation={
            "people": people,
            **{
                group: units
                for group in ("tax_units", "spm_units", "families", "marital_units")
            },
            "households": {
                "first": {
                    **units["first"],
                    "state_code": {YEAR: "IN"},
                    "county": {YEAR: LAKE},
                },
                "second": {**units["second"], "state_code": {YEAR: "CA"}},
            },
        }
    )
    household = simulation.populations["person"].household
    names = entered_county_str(household, period(when)).tolist()
    assert names == [LAKE, LAKE, LAKE, "UNKNOWN"]
