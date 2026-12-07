import pytest

from policyengine_us import Simulation
from policyengine_us.tools.geography.block_resolver import GeographyConflictError


def _two_household_situation() -> dict:
    return {
        "people": {
            "person_1": {"age": {"2026": 30}},
            "person_2": {"age": {"2026": 40}},
        },
        "tax_units": {
            "tax_unit_1": {"members": ["person_1"]},
            "tax_unit_2": {"members": ["person_2"]},
        },
        "spm_units": {
            "spm_unit_1": {"members": ["person_1"]},
            "spm_unit_2": {"members": ["person_2"]},
        },
        "families": {
            "family_1": {"members": ["person_1"]},
            "family_2": {"members": ["person_2"]},
        },
        "households": {
            "household_1": {
                "members": ["person_1"],
                "state_code": {"2026": "NY"},
                "county_fips": {"2026": "36059"},
            },
            "household_2": {
                "members": ["person_2"],
                "state_code": {"2026": "CA"},
                "county_fips": {"2026": "06037"},
            },
        },
    }


def test_county_with_valid_fips_resolves_through_block_spine():
    simulation = Simulation(situation=_two_household_situation())

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "NASSAU_COUNTY_NY",
        "LOS_ANGELES_COUNTY_CA",
    ]
    assert simulation.calculate("county_fips", 2026).tolist() == ["36059", "06037"]


def test_county_with_empty_fips_resolves_to_first_populated_block_in_state():
    situation = _two_household_situation()
    situation["households"]["household_1"]["county_fips"] = {"2026": ""}
    situation["households"]["household_2"]["county_fips"] = {"2026": ""}
    simulation = Simulation(situation=situation)

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "ALBANY_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
    ]
    assert simulation.calculate("county_fips", 2026).tolist() == ["36001", "06001"]


def test_county_with_mixed_fips_preserves_known_rows_and_resolves_missing():
    situation = _two_household_situation()
    situation["households"]["household_2"]["county_fips"] = {"2026": ""}
    simulation = Simulation(situation=situation)

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "NASSAU_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
    ]
    assert simulation.calculate("county_fips", 2026).tolist() == ["36059", "06001"]


def test_county_with_invalid_fips_raises_geography_conflict_error():
    situation = _two_household_situation()
    situation["households"]["household_1"]["county_fips"] = {"2026": "99999"}
    situation["households"]["household_2"]["county_fips"] = {"2026": "88888"}

    with pytest.raises(GeographyConflictError):
        Simulation(situation=situation)
