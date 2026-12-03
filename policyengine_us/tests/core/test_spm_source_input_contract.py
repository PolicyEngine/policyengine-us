"""Source inputs retain explicit roles and scope without unsafe coercion."""

import numpy as np
import pytest
from policyengine_core.enums import Enum
from policyengine_core.periods import ETERNITY, YEAR
from spm_calculator.errors import SPMInputError

from policyengine_us import Simulation
from policyengine_us.spm import DATASET_SOURCE_INPUTS, REJECTED_DATASET_INPUTS
from policyengine_us.system import system


def test_source_contract_is_disjoint_and_matches_registered_role():
    assert DATASET_SOURCE_INPUTS == {
        "is_spm_independent_minor_role",
        "spm_unit_spm_universe_status",
    }
    assert not DATASET_SOURCE_INPUTS & REJECTED_DATASET_INPUTS
    variable = system.variables["is_spm_independent_minor_role"]
    assert variable.entity.key == "person"
    assert variable.value_type is bool
    assert variable.definition_period == ETERNITY
    assert variable.formulas  # Household fallback remains available.
    scope = system.variables["spm_unit_spm_universe_status"]
    assert scope.entity.key == "spm_unit"
    assert scope.value_type is Enum
    assert scope.definition_period == YEAR
    assert scope.default_value.name == "UNRESOLVED"
    assert {value.name for value in scope.possible_values} == {
        "INCLUDED",
        "OUTSIDE",
        "UNRESOLVED",
    }
    assert scope.formulas  # A situation fallback is separate from the enum default.


@pytest.mark.parametrize("source_role,adults", [(None, 1), (False, 1), (True, 2)])
def test_observed_role_can_override_household_fallback(source_role, adults):
    head = {"age": {2024: 40}, "is_household_head": True}
    minor = {"age": {2024: 17}}
    if source_role is not None:
        head["is_spm_independent_minor_role"] = True
        minor["is_spm_independent_minor_role"] = source_role
    simulation = Simulation(
        situation={
            "people": {
                "head": head,
                "minor": minor,
            },
            "households": {"household": {"members": ["head", "minor"]}},
            "spm_units": {"unit": {"members": ["head", "minor"]}},
        }
    )
    assert simulation.calculate("spm_measurement_adults", 2024).tolist() == [adults]
    assert simulation.calculate("is_spm_independent_minor_role", ETERNITY).tolist() == [
        True,
        bool(source_role),
    ]


@pytest.mark.parametrize("status", [65536, 65537, np.uint64(2**64 - 1)])
def test_invalid_scope_indices_remain_unresolved(status):
    simulation = Simulation(
        situation={"age": {2024: 40}},
        spm={"geography_kind": "national"},
    )
    simulation.set_input("spm_unit_spm_universe_status", 2024, np.array([status]))
    assert simulation.calculate(
        "spm_unit_spm_universe_status", 2024, decode_enums=True
    ).tolist() == ["UNRESOLVED"]
    with pytest.raises(SPMInputError) as error:
        simulation.calculate("spm_unit_spm_threshold", 2024)
    assert error.value.code == "SPM_UNIVERSE_REQUIRED"


def test_unknown_scope_name_raises_typed_error_on_input():
    simulation = Simulation(situation={"age": {2024: 40}})
    with pytest.raises(SPMInputError) as error:
        simulation.set_input("spm_unit_spm_universe_status", 2024, ["INCLUDD"])
    assert error.value.code == "SPM_UNIVERSE_REQUIRED"


@pytest.mark.parametrize("status", [65536, 65537, "INCLUDD"])
def test_explicit_household_scope_raises_typed_error(status):
    with pytest.raises(SPMInputError) as error:
        simulation = Simulation(
            situation={
                "people": {"adult": {"age": {2024: 40}}},
                "spm_units": {
                    "unit": {
                        "members": ["adult"],
                        "spm_unit_spm_universe_status": {2024: status},
                    }
                },
            },
            spm={"geography_kind": "national"},
        )
        simulation.calculate("spm_unit_spm_threshold", 2024)
    assert error.value.code == "SPM_UNIVERSE_REQUIRED"


@pytest.mark.parametrize("allocation", [-1, np.inf])
def test_invalid_housing_allocation_raises_typed_error(allocation):
    simulation = Simulation(situation={"age": {2024: 40}})
    simulation.set_input("spm_unit_allocated_housing_subsidy", 2024, [allocation])
    with pytest.raises(SPMInputError) as error:
        simulation.calculate("spm_unit_capped_housing_subsidy", 2024)
    assert error.value.code == "SPM_HOUSING_ASSISTANCE_INVALID"


@pytest.mark.parametrize("declaration", [np.array([1]), np.array(["OUTSIDE"])])
def test_outside_measurements_remain_missing(declaration):
    simulation = Simulation(situation={"age": {2024: 40}})
    simulation.set_input("spm_unit_spm_universe_status", 2024, declaration)
    for variable in ("spm_unit_income_decile", "spm_unit_net_income"):
        assert np.isnan(simulation.calculate(variable, 2024)).all()


def test_spm_deciles_are_missing_with_zero_included_weight():
    simulation = Simulation(
        situation={
            "people": {"a": {"age": 40}, "b": {"age": 40}},
            "households": {"home": {"members": ["a", "b"]}},
            "spm_units": {
                "included": {
                    "members": ["a"],
                    "spm_unit_spm_universe_status": "INCLUDED",
                    "spm_unit_weight": 0,
                    "spm_unit_oecd_equiv_net_income": 100,
                },
                "outside": {
                    "members": ["b"],
                    "spm_unit_spm_universe_status": "OUTSIDE",
                    "spm_unit_weight": 100,
                },
            },
        },
        default_input_period=2024,
    )
    # The included person's weight is 0 × 1. The outside weight contributes 0.
    assert np.isnan(simulation.calculate("spm_unit_income_decile", 2024)).all()
