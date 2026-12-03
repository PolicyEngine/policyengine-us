import logging

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_us.spm import SPMInputError, masked_policyengine_amount
from policyengine_us.system import _prepare_geography_inputs
from policyengine_us.tools.geography.state_assignment import (
    reconcile_geography_with_state,
)
from policyengine_us.tools.local_sales_tax_geography import sales_tax_location

from policyengine_us import Simulation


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


def test_county_with_valid_fips_skips_first_county_fallback():
    simulation = Simulation(situation=_two_household_situation())
    simulation.trace = True

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "NASSAU_COUNTY_NY",
        "LOS_ANGELES_COUNTY_CA",
    ]
    assert simulation.tracer.get_nb_requests("first_county_in_state") == 0


def test_county_with_missing_fips_uses_first_county_fallback():
    situation = _two_household_situation()
    situation["households"]["household_1"]["county_fips"] = {"2026": ""}
    situation["households"]["household_2"]["county_fips"] = {"2026": ""}
    simulation = Simulation(situation=situation)
    simulation.trace = True

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "ALBANY_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
    ]
    assert simulation.tracer.get_nb_requests("first_county_in_state") == 1


def test_county_with_mixed_fips_preserves_known_rows_and_falls_back():
    situation = _two_household_situation()
    situation["households"]["household_2"]["county_fips"] = {"2026": ""}
    simulation = Simulation(situation=situation)
    simulation.trace = True

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "NASSAU_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
    ]
    assert simulation.tracer.get_nb_requests("first_county_in_state") == 1


def test_county_with_invalid_fips_uses_first_county_fallback():
    situation = _two_household_situation()
    situation["households"]["household_1"]["county_fips"] = {"2026": "99999"}
    situation["households"]["household_2"]["county_fips"] = {"2026": "88888"}
    simulation = Simulation(situation=situation)
    simulation.trace = True

    county_str = simulation.calculate("county_str", 2026)

    assert county_str.tolist() == [
        "ALBANY_COUNTY_NY",
        "ALAMEDA_COUNTY_CA",
    ]
    assert simulation.tracer.get_nb_requests("first_county_in_state") == 1


def household_simulation(*, count=1):
    people = {str(i): {"age": {"2025": 40}} for i in range(count)}
    groups = {str(i): {"members": [str(i)]} for i in range(count)}
    simulation = Simulation(
        situation={"people": people, "households": groups},
        spm={"geography_kind": "national"},
    )
    # Supply the same holder inputs as a dataset loader using household data.
    simulation.is_over_dataset = True
    return simulation


def test_fips_overrides_stored_state_and_county():
    sim = household_simulation()
    sim.set_input("state_fips", 2025, [28])
    sim.set_input("state_code", 2025, ["CA"])
    sim.set_input("county_fips", 2025, ["06037"])
    reconcile_geography_with_state(sim)
    assert sim.calculate("state_code_str", 2025).tolist() == ["MS"]
    assert sim.calculate("county_str", 2025).tolist() == ["ADAMS_COUNTY_MS"]


def test_blank_state_label_is_reconciled_before_backfill():
    sim = household_simulation()
    sim.set_input("state_fips", 2025, [28])
    sim.set_input("state_code_str", 2025, [""])
    _prepare_geography_inputs(sim)
    assert sim.calculate("state_code_str", 2025).tolist() == ["MS"]


@pytest.mark.parametrize(
    ("column", "value"),
    [("county_fips", "06037"), ("county", "LOS_ANGELES_COUNTY_CA")],
)
def test_round_trip_restores_original_county_and_late_zip(column, value):
    sim = household_simulation()
    sim.set_input("state_fips", 2024, [6])
    sim.set_input("state_fips", 2025, [28])
    sim.set_input("state_fips", 2026, [6])
    sim.set_input(column, 2024, [value])
    sim.set_input("zip_code", 2025, ["90001"])
    reconcile_geography_with_state(sim)
    assert [sim.calculate("county_str", year)[0] for year in (2026, 2025, 2024)] == [
        "LOS_ANGELES_COUNTY_CA",
        "ADAMS_COUNTY_MS",
        "LOS_ANGELES_COUNTY_CA",
    ]
    assert [sim.calculate("zip_code", year)[0] for year in (2025, 2026)] == [
        "UNKNOWN",
        "90001",
    ]
    assert [sim.calculate("county_is_imputed", year)[0] for year in (2025, 2026)] == [
        True,
        False,
    ]


def test_gap_uses_in_force_county_before_later_observation():
    sim = household_simulation()
    sim.set_input("state_fips", 2024, [6])
    sim.set_input("state_fips", 2026, [28])
    sim.set_input("county", 2024, ["LOS_ANGELES_COUNTY_CA"])
    sim.set_input("county", 2026, ["ALAMEDA_COUNTY_CA"])
    reconcile_geography_with_state(sim)
    assert sim.calculate("county_str", 2025).tolist() == ["LOS_ANGELES_COUNTY_CA"]


def test_zip_year_is_checked_against_carried_county():
    sim = household_simulation()
    sim.set_input("state_fips", 2024, [28])
    sim.set_input("county_fips", 2024, ["06037"])
    sim.set_input("zip_code", 2025, ["90001"])
    reconcile_geography_with_state(sim)
    assert sim.calculate("zip_code", 2025).tolist() == ["UNKNOWN"]


def test_local_cleanup_preserves_unaffected_flags():
    sim = household_simulation(count=2)
    sim.set_input("state_fips", 2025, [28, 36])
    sim.set_input("county", 2025, ["LOS_ANGELES_COUNTY_CA", "ALBANY_COUNTY_NY"])
    sim.set_input("in_nyc", 2025, [True, True])
    reconcile_geography_with_state(sim)
    assert sim.calculate("in_nyc", 2025).tolist() == [False, True]


def test_first_county_override_yields_to_fips():
    sim = household_simulation()
    sim.set_input("state_fips", 2025, [28])
    sim.set_input("first_county_in_state", 2025, ["ALAMEDA_COUNTY_CA"])
    reconcile_geography_with_state(sim)
    assert sim.calculate("county_str", 2025).tolist() == ["ADAMS_COUNTY_MS"]


def test_full_place_geoid_and_affirmative_yonkers_flag_name_the_state():
    sim = household_simulation(count=3)
    sim.set_input("state_fips", 2025, [28, 28, 36])
    sim.set_input("place_fips", 2025, ["0644000", "", "51000"])
    sim.set_input("in_yonkers", 2025, [False, True, True])
    sim.set_input("zip_code", 2025, ["90001", "10701", "10701"])
    reconcile_geography_with_state(sim)
    assert (
        sim.calculate("place_fips", 2025).tolist(),
        sim.calculate("in_yonkers", 2025).tolist(),
        sim.calculate("zip_code", 2025).tolist(),
    ) == (["", "", "51000"], [False, False, True], ["UNKNOWN", "UNKNOWN", "10701"])


def test_imputed_county_is_not_an_address():
    sim = household_simulation(count=2)
    sim.set_input("state_fips", 2025, [36, 36])
    sim.set_input("county", 2025, ["LOS_ANGELES_COUNTY_CA", "ALBANY_COUNTY_NY"])
    reconcile_geography_with_state(sim)
    assert sim.calculate("county_str", 2025).tolist() == ["ALBANY_COUNTY_NY"] * 2
    assert sales_tax_location(sim.household, period(2025)).county_fips.tolist() == [
        "",
        "36001",
    ]
    assert sim.calculate("county_is_imputed", 2025).tolist() == [True, False]


def test_both_county_warning_categories_are_reported(caplog):
    sim = household_simulation()
    sim.set_input("county_fips", 2024, np.array([6037], dtype=object))
    sim.set_input("county_fips", 2025, ["06999"])
    with caplog.at_level(logging.WARNING):
        reconcile_geography_with_state(sim)
    assert "county_fips holds numbers" in caplog.text
    assert "such as 06999" in caplog.text


@pytest.mark.parametrize("threshold", [True, False])
def test_spm_error_qualifies_the_role_fallback(threshold):
    sim = household_simulation()
    sim.set_input("age", 2025, [16])
    sim.set_input("is_household_head", "eternity", [True])
    sim.set_input("is_spm_independent_minor_role", "eternity", [False])
    with pytest.raises(SPMInputError) as caught:
        if threshold:
            sim.calculate("spm_unit_spm_threshold", 2025)
        else:
            masked_policyengine_amount(
                sim.spm_unit, period(2025), "housing_portion", [True]
            )
    assert caught.value.code == "SPM_COMPOSITION_REQUIRED"
    assert "only when the source role is absent" in str(caught.value)
    assert "__ETERNITY" in str(caught.value)
