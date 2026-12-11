"""Integration coverage for text geography input validation."""

from copy import copy
from decimal import Decimal
from fractions import Fraction

import h5py
import numpy as np
import pandas as pd
import pytest
from policyengine_core.errors import ReadOnlySimulationError

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.spm import (
    TEXT_GEOGRAPHY_INPUT_FORMS,
    validate_text_geography_input,
)


YEAR = 2024
SYSTEM = CountryTaxBenefitSystem()
TEXT_VALUES = {
    "block_geoid": "010010201001001",
    "cbsa_code": "01234",
    "county_fips": "01001",
    "county_str": "AUTAUGA COUNTY, AL",
    "place_fips": "01234",
    "puma": "00100",
    "sldl": "001",
    "sldu": "001",
    "state_code_str": "AL",
    "state_group_str": "CONTIGUOUS_US",
    "tax_unit_state": "AL",
    "three_digit_zip_code": "021",
    "tract_geoid": "01001020100",
    "vtd": "001",
    "zcta": "02134",
    "zip_code": "02134",
}


def make_simulation(household_inputs=None, system=SYSTEM):
    household = {"members": ["person"]}
    household.update(household_inputs or {})
    return Simulation(
        tax_benefit_system=system,
        situation={
            "people": {"person": {}},
            "households": {"household": household},
            "tax_units": {"tax_unit": {"members": ["person"]}},
            "spm_units": {"spm_unit": {"members": ["person"]}},
            "families": {"family": {"members": ["person"]}},
            "marital_units": {"marital_unit": {"members": ["person"]}},
        },
    )


@pytest.mark.parametrize("variable_name", sorted(TEXT_VALUES))
def test_text_geography_accepts_text_including_leading_zero(variable_name):
    value = TEXT_VALUES[variable_name]
    simulation = make_simulation()
    simulation.set_input(variable_name, YEAR, np.array([value], dtype=object))
    assert simulation.calculate(variable_name, YEAR)[0] == value


@pytest.mark.parametrize("variable_name", sorted(set(TEXT_VALUES) - {"county_fips"}))
def test_text_geography_rejects_numpy_numeric_input(variable_name):
    simulation = make_simulation()
    with pytest.raises(ValueError, match=rf"^{variable_name} must be supplied as"):
        simulation.set_input(variable_name, YEAR, np.int64(2134))


@pytest.mark.parametrize(
    "value",
    [Decimal("2134"), Fraction(1067, 2), 10**1000, complex(float("nan"), 1)],
)
def test_numeric_zip_types_raise_clear_value_error(value):
    with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
        make_simulation().set_input("zip_code", YEAR, value)


@pytest.mark.parametrize("missing", [float("nan"), np.float64("nan"), pd.NA, None])
def test_missing_text_geography_keeps_core_input_behavior(missing):
    simulation = make_simulation()
    simulation.set_input("zip_code", YEAR, np.array([missing], dtype=object))


def test_numeric_zip_is_rejected_during_situation_construction():
    with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
        make_simulation({"zip_code": {str(YEAR): 2134}})


def test_partial_system_without_geography_variables_constructs():
    """The constructor must not request absent US variables from Core."""
    system = copy(SYSTEM)
    system.variables = dict(SYSTEM.variables)
    del system.variables["block_geoid"]
    simulation = make_simulation(system=system)
    assert simulation.tax_benefit_system is not None


def test_numeric_zip_on_read_only_simulation_keeps_core_error():
    simulation = make_simulation()
    simulation.make_read_only()
    with pytest.raises(ReadOnlySimulationError):
        simulation.set_input("zip_code", YEAR, np.int64(2134))


def test_numeric_zip_is_rejected_on_a_branch():
    branch = make_simulation().get_branch("numeric_zip")
    with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
        branch.set_input("zip_code", YEAR, np.int64(2134))


def test_mixed_text_numeric_sequence_is_not_coerced_to_text():
    with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
        make_simulation().set_input("zip_code", YEAR, ["02134", 2134])


def test_text_geography_inventory_covers_household_geography_strings():
    assert set(TEXT_GEOGRAPHY_INPUT_FORMS) == set(TEXT_VALUES)


def test_validate_text_geography_accepts_hdf5_strings_and_rejects_hdf5_numbers():
    with h5py.File("geography", "w", driver="core", backing_store=False) as dataset:
        fixed = dataset.create_dataset("fixed", data=np.array([b"02134"], dtype="S5"))
        vlen = dataset.create_dataset("vlen", data=["02134"], dtype=h5py.string_dtype())
        numeric = dataset.create_dataset("numeric", data=np.array([2134]))
        validate_text_geography_input("zip_code", fixed)
        validate_text_geography_input("zip_code", vlen)
        with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
            validate_text_geography_input("zip_code", numeric)
