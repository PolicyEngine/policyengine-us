"""Integration coverage for text geography input validation."""

from copy import copy
from datetime import date
from decimal import Decimal
from fractions import Fraction

import h5py
import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.errors import ReadOnlySimulationError, VariableNotFoundError
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import Microsimulation, Simulation
from policyengine_us.spm import (
    TEXT_GEOGRAPHY_INPUT_FORMS,
    SPMSimulationMixin,
    share_spm_policy,
    validate_text_geography_input,
)
from policyengine_us.system import system as SYSTEM

YEAR = 2024
TEXT_VALUES = {
    "block_geoid": "010010201001001",
    "cbsa_code": "01234",
    "county_fips": "01001",
    "county_str": "AUTAUGA_COUNTY_AL",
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


def make_simulation(household_inputs=None, system=None):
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


@pytest.mark.parametrize(
    "variable_name",
    [
        "zip_code",
        "zcta",
        "three_digit_zip_code",
        "cbsa_code",
        "place_fips",
        "puma",
        "tract_geoid",
        "block_geoid",
    ],
)
def test_numeric_geography_restores_leading_zeroes(variable_name):
    expected = TEXT_VALUES[variable_name]
    simulation = make_simulation()
    simulation.set_input(variable_name, YEAR, np.int64(expected))
    assert simulation.calculate(variable_name, YEAR)[0] == expected


@pytest.mark.parametrize(
    "variable_name",
    [
        "sldl",
        "sldu",
        "vtd",
        "county_str",
        "state_code_str",
        "state_group_str",
        "tax_unit_state",
    ],
)
def test_text_only_geography_rejects_numpy_numeric_input(variable_name):
    simulation = make_simulation()
    with pytest.raises(ValueError, match=rf"^{variable_name} must be supplied as"):
        simulation.set_input(variable_name, YEAR, np.int64(2134))


@pytest.mark.parametrize(
    "value",
    [
        -1,
        2134.5,
        True,
        np.bool_(False),
        100_000,
        np.inf,
        Decimal("2134.5"),
        Fraction(1067, 2),
        10**1000,
        complex(float("nan"), 1),
        np.array([True]),
        np.array([2134, -1]),
        np.array([2134.5]),
        np.array([100_000], dtype=np.uint64),
        ["02134", False],
    ],
)
def test_numeric_zip_types_raise_clear_value_error(value):
    with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
        make_simulation().set_input("zip_code", YEAR, value)


def test_float_geoid_requires_sufficient_precision():
    simulation = make_simulation()
    simulation.set_input("block_geoid", YEAR, np.array([360610001001000.0]))
    assert simulation.calculate("block_geoid", YEAR)[0] == "360610001001000"
    with pytest.raises(ValueError, match="block_geoid"):
        simulation.set_input(
            "block_geoid", YEAR, np.array([360610001001000], dtype=np.float32)
        )


def test_nullable_float_column_keeps_its_precision_and_missing_values():
    values = pd.Series([2134, pd.NA], dtype="Float32")
    result = validate_text_geography_input("zip_code", values)
    assert result[0] == "02134" and result[1] is pd.NA
    with pytest.raises(ValueError, match="block_geoid"):
        validate_text_geography_input(
            "block_geoid", pd.Series([360610001001000, pd.NA], dtype="Float32")
        )


@pytest.mark.parametrize("zip_code", [2134, 2134.0, "02134"])
def test_household_zip_selects_the_same_medicaid_rating_area(zip_code):
    simulation = make_simulation(
        {"zip_code": {"2024": zip_code}, "county_str": {"2024": "UNKNOWN"}}
    )
    assert simulation.calculate("zip_code", YEAR)[0] == "02134"
    assert simulation.calculate("three_digit_zip_code", YEAR)[0] == "021"
    assert simulation.calculate("medicaid_rating_area", YEAR)[0] == 5


def test_household_repairs_each_period_before_medicaid_zip_fallback():
    simulation = make_simulation(
        {
            "three_digit_zip_code": {"2024": 21, "2025": 911},
            "county_str": {"2024": "UNKNOWN", "2025": "UNKNOWN"},
        }
    )
    for year, prefix, area in [(2024, "021", 5), (2025, "911", 15)]:
        assert simulation.calculate("three_digit_zip_code", year)[0] == prefix
        assert simulation.calculate("medicaid_rating_area", year)[0] == area


def test_household_rejects_invalid_prefix_and_shows_county_lookup_key():
    with pytest.raises(ValueError, match="three_digit_zip_code"):
        make_simulation({"three_digit_zip_code": {"2024": 2134}})
    with pytest.raises(ValueError, match="AUTAUGA_COUNTY_AL"):
        make_simulation({"county_str": {"2024": 1}})


@pytest.mark.parametrize("missing", [float("nan"), np.float64("nan"), pd.NA, None])
def test_missing_text_geography_keeps_core_input_behavior(missing):
    simulation = make_simulation()
    simulation.set_input("zip_code", YEAR, np.array([missing], dtype=object))


@pytest.mark.parametrize(
    ("variable_name", "expected"),
    [("zip_code", "00000"), ("three_digit_zip_code", "000")],
)
def test_numeric_geography_in_us_situation_and_standalone_core_builder(
    variable_name, expected
):
    simulation = make_simulation({variable_name: {str(YEAR): 0}})
    assert simulation.calculate(variable_name, YEAR)[0] == expected

    # The policy YAML runner hands its input mapping to Core's own builder.
    builder = SimulationBuilder()
    builder.set_default_period(str(YEAR))
    simulation = builder.build_from_dict(
        share_spm_policy(SYSTEM), {"age": [30], variable_name: [0]}
    )
    assert isinstance(simulation, CoreSimulation)
    assert not isinstance(simulation, SPMSimulationMixin)
    assert simulation.calculate(variable_name, YEAR)[0] == 0


def test_partial_system_without_geography_variables_constructs():
    """A partial registry can construct and retains Core's setter error."""
    system = copy(SYSTEM)
    system.variables = dict(SYSTEM.variables)
    del system.variables["block_geoid"]
    simulation = make_simulation(system=system)
    with pytest.raises(VariableNotFoundError, match="block_geoid"):
        simulation.set_input("block_geoid", YEAR, np.int64(-1))


@pytest.mark.parametrize("status", ["neutralized", "expired"])
def test_inactive_text_geography_keeps_core_set_input_behavior(status):
    system = copy(SYSTEM)
    variable = copy(SYSTEM.variables["zip_code"])
    system.variables = {**SYSTEM.variables, "zip_code": variable}
    if status == "neutralized":
        system.neutralize_variable("zip_code")
    else:
        variable.end = date(YEAR - 1, 12, 31)
    simulation = make_simulation(system=system)

    simulation.set_input("zip_code", YEAR, np.int64(-1))

    assert not simulation.get_holder("zip_code").get_known_periods()


def test_numeric_zip_on_read_only_simulation_keeps_core_error():
    simulation = make_simulation()
    simulation.make_read_only()
    with pytest.raises(ReadOnlySimulationError):
        simulation.set_input("zip_code", YEAR, np.int64(-1))


def test_numeric_zip_is_padded_only_on_the_target_branch():
    parent = make_simulation({"zip_code": {"2024": "90034"}})
    branch = parent.get_branch("numeric_zip")
    branch.set_input("zip_code", YEAR, np.int64(2134))
    assert branch.calculate("zip_code", YEAR)[0] == "02134"
    assert parent.calculate("zip_code", YEAR)[0] == "90034"


def test_mixed_sequence_preserves_existing_text_and_missing_values():
    values = ["2134", "90019-1234", 2134, Decimal(2134), None, pd.NA, np.nan]
    result = validate_text_geography_input("zip_code", values)
    assert result[:4].tolist() == ["2134", "90019-1234", "02134", "02134"]
    assert result[4] is None and result[5] is pd.NA and np.isnan(result[6])


def test_numeric_column_preserves_nan_and_source_values():
    values = np.array([2134.0, np.nan, 90034.0])
    result = validate_text_geography_input("zip_code", values)
    assert result[0] == "02134" and np.isnan(result[1]) and result[2] == "90034"
    np.testing.assert_equal(values, [2134.0, np.nan, 90034.0])


def test_text_geography_inventory_covers_registered_geography_strings():
    registered_strings = {
        name
        for name, variable in SYSTEM.variables.items()
        if variable.value_type is str
        and variable.entity.key in {"household", "tax_unit"}
    }
    # The SNAP regions are program-specific categories derived from enums.
    geography = registered_strings - {"snap_region_str", "snap_utility_region_str"}
    assert set(TEXT_VALUES) == geography
    assert set(TEXT_GEOGRAPHY_INPUT_FORMS) == geography - {"county_fips"}


@pytest.mark.parametrize("numeric_zip", [False, True], ids=["text", "numeric"])
def test_microsimulation_loads_hdf5_text_geography(tmp_path, numeric_zip):
    path = tmp_path / f"synthetic_geography_{YEAR}.h5"
    with h5py.File(path, "w") as stored:
        stored.create_dataset(f"person_id/{YEAR}", data=[1])
        for entity in ("household", "tax_unit", "spm_unit", "family", "marital_unit"):
            stored.create_dataset(f"{entity}_id/{YEAR}", data=[1])
            stored.create_dataset(f"person_{entity}_id/{YEAR}", data=[1])
            stored.create_dataset(f"{entity}_weight/{YEAR}", data=[1.0])
        zip_values = [2134] if numeric_zip else np.array([b"02134"], dtype="S5")
        stored.create_dataset(f"zip_code/{YEAR}", data=zip_values)
        stored.create_dataset(f"zcta/{YEAR}", data=["00002"], dtype=h5py.string_dtype())

    dataset = Dataset.from_file(path)
    assert dataset.data_format == Dataset.TIME_PERIOD_ARRAYS
    simulation = Microsimulation(dataset=dataset)
    assert simulation.calculate("zip_code", YEAR)[0] in {"02134", b"02134"}
    assert simulation.calculate("zcta", YEAR)[0] in {"00002", b"00002"}


@pytest.mark.parametrize(
    ("variable_name", "array", "expected"),
    [
        ("three_digit_zip_code", np.array([21], dtype=np.int8), ["021"]),
        ("three_digit_zip_code", np.array([21], dtype=np.uint8), ["021"]),
        ("zip_code", np.array([2134], dtype=np.int16), ["02134"]),
        ("zip_code", np.array([2134], dtype=np.uint16), ["02134"]),
        ("tract_geoid", np.array([1001020100], dtype=np.int32), ["01001020100"]),
        ("block_geoid", np.array([1001020100], dtype=np.uint32), ["000001001020100"]),
    ],
)
def test_narrow_integer_dtypes_zero_pad_without_overflow(
    variable_name, array, expected
):
    result = validate_text_geography_input(variable_name, array)
    assert list(result) == expected


def test_mixed_sequence_with_narrow_numpy_integer_scalar():
    result = validate_text_geography_input("zip_code", ["02134", np.int16(2134)])
    assert list(result) == ["02134", "02134"]
