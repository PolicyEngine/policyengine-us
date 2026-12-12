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
    SPMSimulationMixin,
    TEXT_GEOGRAPHY_INPUT_FORMS,
    share_spm_policy,
)
from policyengine_us.system import system as SYSTEM

YEAR = 2024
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


@pytest.mark.parametrize("variable_name", sorted(TEXT_GEOGRAPHY_INPUT_FORMS))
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


@pytest.mark.parametrize(
    ("variable_name", "width"),
    [("zip_code", "five-digit"), ("three_digit_zip_code", "three-digit")],
)
def test_numeric_geography_in_us_situation_and_standalone_core_builder(
    variable_name, width
):
    with pytest.raises(
        ValueError, match=rf"^{variable_name} must be supplied as a {width} string"
    ):
        make_simulation({variable_name: {str(YEAR): 0}})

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
        simulation.set_input("block_geoid", YEAR, np.int64(0))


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

    simulation.set_input("zip_code", YEAR, np.int64(0))

    assert not simulation.get_holder("zip_code").get_known_periods()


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
        zip_values = [0] if numeric_zip else np.array([b"00001"], dtype="S5")
        stored.create_dataset(f"zip_code/{YEAR}", data=zip_values)
        stored.create_dataset(f"zcta/{YEAR}", data=["00002"], dtype=h5py.string_dtype())

    dataset = Dataset.from_file(path)
    assert dataset.data_format == Dataset.TIME_PERIOD_ARRAYS
    if numeric_zip:
        with pytest.raises(ValueError, match=r"^zip_code must be supplied as"):
            Microsimulation(dataset=dataset)
    else:
        simulation = Microsimulation(dataset=dataset)
        assert simulation.calculate("zip_code", YEAR)[0] in {"00001", b"00001"}
        assert simulation.calculate("zcta", YEAR)[0] in {"00002", b"00002"}
