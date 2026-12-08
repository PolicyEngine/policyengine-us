"""End-to-end tests for the unified 2020 Census block geography spine (#11822, #10931)."""

import numpy as np
import pandas as pd
import pytest

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.system import system
from policyengine_us.tools.geography.block_resolver import (
    GeographyConflictError,
    load_block_spine,
    resolve_block_geoid,
)


def _single_household(year: int = 2026, **household_inputs) -> dict:
    return {
        "people": {"person": {"age": {year: 30}}},
        "households": {
            "household": {
                "members": ["person"],
                **{k: {year: v} for k, v in household_inputs.items()},
            }
        },
        "tax_units": {"tax_unit": {"members": ["person"]}},
        "spm_units": {"spm_unit": {"members": ["person"]}},
        "families": {"family": {"members": ["person"]}},
        "marital_units": {"marital_unit": {"members": ["person"]}},
    }


def test_first_county_in_state_is_retired():
    assert "first_county_in_state" not in system.variables


def test_nyc_place_condition_matches_five_boroughs_on_full_spine():
    spine = load_block_spine()
    pop = spine.populated_mask
    nyc_counties = np.isin(
        spine.int_columns["county_fips"], [36005, 36047, 36061, 36081, 36085]
    )
    nyc_place = spine.column_mask("state_fips", 36) & spine.column_mask(
        "place_fips", 51000
    )
    assert int((pop & nyc_counties & ~nyc_place).sum()) == 0
    assert int((pop & ~nyc_counties & nyc_place).sum()) == 0


def test_explicit_block_geoid_derives_every_structural_and_crosswalk_rung():
    sim = Simulation(situation=_single_household(2026, block_geoid="240317012011000"))

    assert int(sim.calculate("state_fips", 2026)[0]) == 24
    assert sim.calculate("state_code_str", 2026)[0] == "MD"
    assert sim.calculate("county_fips", 2026)[0] == "24031"
    assert sim.calculate("county_str", 2026)[0] == "MONTGOMERY_COUNTY_MD"
    assert sim.calculate("tract_geoid", 2026)[0] == "24031701201"
    assert sim.calculate("place_fips", 2026)[0] == "56337"
    assert sim.calculate("zcta", 2026)[0] == "20852"
    assert sim.calculate("zip_code", 2026)[0] == "20852"
    assert sim.calculate("three_digit_zip_code", 2026)[0] == "208"
    assert int(sim.calculate("congressional_district_geoid", 2026)[0]) == 2408
    assert sim.calculate("cbsa_code", 2026)[0] == "47900"
    assert sim.calculate("school_district", 2026)[0] == "2400480"
    assert float(sim.calculate("hud_fair_market_rent", 2026)[0]) > 0


def test_coarse_state_only_resolves_deterministically_with_no_unknown_leakage():
    sim_md = Simulation(situation=_single_household(2026, state_name="MD"))
    assert sim_md.calculate("block_geoid", 2026)[0] == "240010001001000"
    assert sim_md.calculate("county_fips", 2026)[0] == "24001"
    assert sim_md.calculate("county_str", 2026)[0] == "ALLEGANY_COUNTY_MD"
    assert sim_md.calculate("zip_code", 2026)[0] == "21766"
    assert float(sim_md.calculate("hud_fair_market_rent", 2026)[0]) > 0

    sim_ca = Simulation(situation=_single_household(2026, state_name="CA"))
    assert sim_ca.calculate("county_fips", 2026)[0] == "06001"
    assert sim_ca.calculate("county_str", 2026)[0] == "ALAMEDA_COUNTY_CA"
    assert bool(sim_ca.calculate("in_ala", 2026)[0]) is True
    assert sim_ca.calculate("zip_code", 2026)[0] != "UNKNOWN"
    assert len(sim_ca.calculate("zip_code", 2026)[0]) == 5


def test_cross_border_intersections_restrict_to_exact_jurisdiction():
    # ZIP 20815 straddles MD and DC; constraining state_code=MD selects MD.
    sim_md = Simulation(
        situation=_single_household(2026, state_code="MD", zip_code="20815")
    )
    assert sim_md.calculate("state_code_str", 2026)[0] == "MD"
    assert sim_md.calculate("county_fips", 2026)[0] == "24031"
    assert sim_md.calculate("zip_code", 2026)[0] == "20815"

    # ZIP 11001 (Floral Park) straddles Queens (NYC) and Nassau County (outside NYC).
    sim_nyc = Simulation(
        situation=_single_household(2026, in_nyc=True, zip_code="11001")
    )
    assert sim_nyc.calculate("county_fips", 2026)[0] == "36081"
    assert sim_nyc.calculate("place_fips", 2026)[0] == "51000"
    assert bool(sim_nyc.calculate("in_nyc", 2026)[0]) is True

    sim_nassau = Simulation(
        situation=_single_household(2026, in_nyc=False, zip_code="11001")
    )
    assert sim_nassau.calculate("county_fips", 2026)[0] == "36059"
    assert bool(sim_nassau.calculate("in_nyc", 2026)[0]) is False


def test_place_flags_derive_from_place_fips_and_constrain_intersection():
    sim_nyc = Simulation(situation=_single_household(2026, in_nyc=True))
    assert sim_nyc.calculate("place_fips", 2026)[0] == "51000"
    assert bool(sim_nyc.calculate("in_nyc", 2026)[0]) is True

    sim_yonkers = Simulation(situation=_single_household(2026, in_yonkers=True))
    assert sim_yonkers.calculate("state_code_str", 2026)[0] == "NY"
    assert sim_yonkers.calculate("place_fips", 2026)[0] == "84000"
    assert bool(sim_yonkers.calculate("in_yonkers", 2026)[0]) is True
    assert bool(sim_yonkers.calculate("in_nyc", 2026)[0]) is False

    sim_wilmington = Simulation(situation=_single_household(2026, in_wilmington=True))
    assert sim_wilmington.calculate("state_code_str", 2026)[0] == "DE"
    assert sim_wilmington.calculate("place_fips", 2026)[0] == "77580"
    assert bool(sim_wilmington.calculate("in_wilmington", 2026)[0]) is True


def test_zip_plus_four_and_puerto_rico_resolve_cleanly():
    sim_zip4 = Simulation(situation=_single_household(2026, zip_code="90019-1234"))
    assert sim_zip4.calculate("state_code_str", 2026)[0] == "CA"
    assert sim_zip4.calculate("county_fips", 2026)[0] == "06037"
    assert sim_zip4.calculate("zip_code", 2026)[0] == "90019"
    assert sim_zip4.calculate("three_digit_zip_code", 2026)[0] == "900"

    sim_pr = Simulation(situation=_single_household(2026, state_code="PR"))
    assert int(sim_pr.calculate("state_fips", 2026)[0]) == 72
    assert sim_pr.calculate("county_fips", 2026)[0] == "72001"
    assert sim_pr.calculate("zip_code", 2026)[0] == "00601"
    assert sim_pr.calculate("three_digit_zip_code", 2026)[0] == "006"


@pytest.mark.parametrize(
    "constraints",
    [
        {"state_name": "CA", "zip_code": "10001"},
        {"state_name": "MD", "county": "LOS_ANGELES_COUNTY_CA"},
        {"in_nyc": True, "state_code": "CA"},
        {"in_nyc": True, "county_fips": "36059"},
        {"state_code": "NY", "county_fips": "99999"},
        {"block_geoid": "240317012011000", "state_code": "CA"},
        {"block_geoid": "999999999999999"},
        {"zip_code": "not-a-zip"},
    ],
)
def test_impossible_or_unknown_geography_raises_conflict_error(constraints):
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid(constraints)
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2026, **constraints))


def test_issue_10931_hud_fmr_and_housing_assistance_without_county_fips():
    # Single Ohio tenant in Franklin County earning $12k, $1,500/mo 1BR rent.
    situation = {
        "people": {
            "person": {
                "age": {2026: 30},
                "employment_income": {2026: 12_000},
                "pre_subsidy_rent": {2026: 18_000},
            }
        },
        "households": {
            "household": {
                "members": ["person"],
                "state_code": {2026: "OH"},
                "county_str": {2026: "FRANKLIN_COUNTY_OH"},
                "bedrooms": {2026: 1},
            }
        },
        "spm_units": {
            "spm_unit": {
                "members": ["person"],
                "spm_unit_tenure_type": {2026: "RENTER"},
                "takes_up_housing_assistance_if_eligible": {2026: True},
            }
        },
        "tax_units": {"tax_unit": {"members": ["person"]}},
        "families": {"family": {"members": ["person"]}},
        "marital_units": {"marital_unit": {"members": ["person"]}},
    }
    sim = Simulation(situation=situation)
    assert sim.calculate("county_fips", 2026)[0] == "39049"
    assert float(sim.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
        14_328.0
    )
    assert bool(sim.calculate("is_eligible_for_housing_assistance", 2026)[0]) is True
    assert float(sim.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        10_728.0
    )

    # Dallas ZIP 75201 without county_fips also gets county_fips + income limits.
    sim_tx = Simulation(
        situation={
            **situation,
            "households": {
                "household": {
                    "members": ["person"],
                    "zip_code": {2026: "75201"},
                    "bedrooms": {2026: 1},
                }
            },
        }
    )
    assert sim_tx.calculate("county_fips", 2026)[0] == "48113"
    assert bool(sim_tx.calculate("is_eligible_for_housing_assistance", 2026)[0]) is True
    assert float(sim_tx.calculate("housing_assistance", 2026)[0]) > 0

    # Chugach Census Area (02063) in 2022 falls forward to 2023 FMR instead of $0.
    sim_ak = Simulation(
        situation=_single_household(2022, state_code="AK", county_fips="02063")
    )
    assert float(sim_ak.calculate("hud_fair_market_rent", 2022)[0]) > 0


def test_microsimulation_dataset_with_block_geoid_derives_all_rungs_vectorized():
    ids = np.array([1, 2, 3])
    dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": ids,
                "person_tax_unit_id": ids,
                "person_spm_unit_id": ids,
                "person_family_id": ids,
                "person_marital_unit_id": ids,
                "age": np.full(3, 40.0),
                "employment_income": np.full(3, 50_000.0),
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "block_geoid": [
                    "240317012011000",  # Montgomery County, MD
                    "360811551032000",  # Queens, NYC (ZCTA 11004)
                    "481130005021008",  # Dallas, TX (ZCTA 75201)
                ],
                "household_weight": np.ones(3),
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": ids}),
        spm_unit=pd.DataFrame({"spm_unit_id": ids}),
        family=pd.DataFrame({"family_id": ids}),
        marital_unit=pd.DataFrame({"marital_unit_id": ids}),
        time_period=2024,
    )
    sim = Microsimulation(dataset=dataset)
    assert sim.calculate("state_code_str", 2024).tolist() == ["MD", "NY", "TX"]
    assert sim.calculate("county_fips", 2024).tolist() == ["24031", "36081", "48113"]
    assert sim.calculate("in_nyc", 2024).tolist() == [False, True, False]
    assert sim.calculate("zip_code", 2024).tolist() == ["20852", "11004", "75201"]
    assert sim.calculate("school_district", 2024).tolist() == [
        "2400480",
        "3620580",
        "4816230",
    ]


@pytest.mark.parametrize(
    "inputs",
    [
        {"state_code": "TX", "county_fips": "53033"},
        {"state_code": "NY", "county_fips": "13089"},
        {"state_code": "NY", "place_fips": "0651000"},
        {"state_code": "TX", "in_nyc": True, "in_yonkers": True},
        {"state_code": "NY", "place_fips": "51000", "in_yonkers": True},
    ],
)
def test_cross_state_and_conflicting_locality_inputs_raise(inputs):
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2025, **inputs))


def test_mixed_outlying_territory_and_state_simulation_preserves_territory():
    sim = Simulation(
        situation={
            "people": {
                "a": {"age": {2024: 40}},
                "b": {"age": {2024: 40}},
            },
            "households": {
                "hh_gu": {"members": ["a"], "state_code": {2024: "GU"}},
                "hh_ca": {"members": ["b"], "state_code": {2024: "CA"}},
            },
        }
    )
    assert sim.calculate("state_code", 2024).decode_to_str().tolist() == ["GU", "CA"]
    assert sim.calculate("county_fips", 2024).tolist() == ["", "06001"]
    assert sim.calculate("block_geoid", 2024).tolist()[0] == ""
    assert sim.calculate("block_geoid", 2024).tolist()[1].startswith("06001")


def test_legacy_cps_three_digit_county_fips_and_in_md_taxes():
    """Legacy CPS datasets storing 1-3 digit county components must resolve cleanly."""
    ids = np.array([1, 2, 3])
    dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": ids,
                "person_tax_unit_id": ids,
                "person_spm_unit_id": ids,
                "person_family_id": ids,
                "person_marital_unit_id": ids,
                "age": np.full(3, 40.0),
                "employment_income": np.full(3, 60_000.0),
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "state_fips": np.array([18, 24, 36], dtype=np.int32),  # IN, MD, NY
                "county_fips": np.array(
                    [97, 31, 61], dtype=np.int32
                ),  # Marion IN, Montgomery MD, Manhattan NY
                "household_weight": np.ones(3),
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": ids}),
        spm_unit=pd.DataFrame({"spm_unit_id": ids}),
        family=pd.DataFrame({"family_id": ids}),
        marital_unit=pd.DataFrame({"marital_unit_id": ids}),
        time_period=2024,
    )
    sim = Microsimulation(dataset=dataset)
    counties = sim.calculate("county_str", 2024).tolist()
    assert counties == [
        "MARION_COUNTY_IN",
        "MONTGOMERY_COUNTY_MD",
        "NEW_YORK_COUNTY_NY",
    ]
    assert sim.calculate("in_nyc", 2024).tolist() == [False, False, True]
    assert float(sim.calculate("in_county_tax", 2024)[0]) > 0
    assert float(sim.calculate("md_flat_rate_county_tax", 2024)[1]) > 0


def test_multi_year_ca_gu_ny_does_not_leak_california_into_guam():
    sim = Simulation(
        situation={
            "people": {"p": {"age": {2024: 40, 2025: 41, 2026: 42}}},
            "households": {
                "hh": {
                    "members": ["p"],
                    "state_code": {2024: "CA", 2025: "GU", 2026: "NY"},
                }
            },
        }
    )
    assert sim.calculate("state_code_str", 2024)[0] == "CA"
    assert sim.calculate("state_code_str", 2025)[0] == "GU"
    assert sim.calculate("block_geoid", 2025)[0] == ""
    assert sim.calculate("state_code_str", 2026)[0] == "NY"
    assert sim.calculate("block_geoid", 2026)[0].startswith("36")


def test_conflicting_monthly_geography_inputs_within_same_year_raise():
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {2025: 35}}},
                "households": {
                    "hh": {
                        "members": ["p"],
                        "state_code": {"2025-01": "CA", "2025-06": "NY"},
                    }
                },
            }
        )


def test_post_init_set_input_synchronizes_block_geoid():
    sim = Simulation(
        situation={
            "people": {"p": {"age": {2025: 40}, "employment_income": {2025: 60_000}}},
            "households": {
                "hh": {
                    "members": ["p"],
                    "state_code": {2025: "CA"},
                    "bedrooms": {2025: 2},
                }
            },
        }
    )
    # Warm 2025 tax + FMR + 2026 carried-over state
    assert sim.calculate("state_code_str", 2025)[0] == "CA"
    assert float(sim.calculate("state_income_tax", 2025)[0]) > 0
    ca_fmr = float(sim.calculate("hud_fair_market_rent", 2025)[0])
    assert sim.calculate("state_code_str", 2026)[0] == "CA"

    # Mutate 2025 state to TX using "year:2025" format; warmed caches must clear!
    sim.set_input("state_code", "year:2025", "TX")
    assert sim.calculate("state_code_str", 2025)[0] == "TX"
    assert sim.calculate("block_geoid", 2025)[0].startswith("48")
    assert float(sim.calculate("state_income_tax", 2025)[0]) == 0.0
    assert float(sim.calculate("hud_fair_market_rent", 2025)[0]) < ca_fmr
    assert sim.calculate("state_code_str", 2026)[0] == "TX"

    # Invalid post-init block_geoid must raise WITHOUT corrupting state
    prev_block = sim.calculate("block_geoid", 2025)[0]
    with pytest.raises(GeographyConflictError):
        sim.set_input("block_geoid", 2025, "100010401003015")
    assert sim.calculate("block_geoid", 2025)[0] == prev_block


def test_nonexistent_gap_block_rejected_and_ct_planning_region_supported():
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2025, block_geoid="100010401003015"))

    # Flat constructor also rejects nonexistent gap block
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system

    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_variables(
            system,
            {
                "age": {2025: 40},
                "block_geoid": {2025: "100010401003015"},
            },
        )

    # All-territory situation mixing state_fips and state_code across years
    sim_terr = Simulation(
        situation={
            "people": {"p": {"age": {2025: 40, 2026: 41}}},
            "households": {
                "hh": {
                    "members": ["p"],
                    "state_fips": {2025: 66},
                    "state_code": {2026: "VI"},
                }
            },
        }
    )
    assert sim_terr.calculate("state_code_str", 2025)[0] == "GU"
    assert sim_terr.calculate("state_code_str", 2026)[0] == "VI"

    # Equivalent same-year spellings (CA == California) must NOT raise
    sim_eq = Simulation(
        situation={
            "people": {"p": {"age": {2025: 40}}},
            "households": {
                "hh": {
                    "members": ["p"],
                    "state_code": {"2025-01": "CA", "2025-06": "California"},
                }
            },
        }
    )
    assert sim_eq.calculate("state_code_str", 2025)[0] == "CA"

    # CT 2022 planning region (09110 Capitol) + Coventry ZIP 06238
    sim_ct = Simulation(
        situation=_single_household(2025, county_fips="09110", zip_code="06238")
    )
    assert sim_ct.calculate("state_code_str", 2025)[0] == "CT"
    assert sim_ct.calculate("zip_code", 2025)[0] == "06238"

    # Chugach (02063) in 2022 uses FY2022 Valdez-Cordova (02261) FMR ($13,800), not FY2023 ($15,384)
    sim_chugach = Simulation(
        situation=_single_household(
            2022, state_code="AK", county_fips="02063", bedrooms=2
        )
    )
    assert float(sim_chugach.calculate("hud_fair_market_rent", 2022)[0]) == 13_800.0

    # Chugach (02063) in 2022 uses FY2022 Valdez-Cordova (02261) income limit ($61,750), not FY2023 ($62,650)
    sim_chugach_il = Simulation(
        situation={
            "people": {"p": {"age": {2022: 30}, "employment_income": {2022: 62_000}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "county_fips": {2022: "02063"},
                    "bedrooms": {2022: 2},
                }
            },
            "families": {"f": {"members": ["p"]}},
            "tax_units": {"t": {"members": ["p"]}},
            "spm_units": {
                "s": {"members": ["p"], "spm_unit_tenure_type": {2022: "RENTER"}}
            },
        }
    )
    assert float(sim_chugach_il.calculate("hud_low_income_limit", 2022)[0]) == 61_750.0
    assert (
        bool(sim_chugach_il.calculate("is_eligible_for_housing_assistance", 2022)[0])
        is False
    )

    # Coventry Capitol block 090138501001000 uses FY2026 Capitol planning region 09110 FMR ($22,380)
    sim_coventry = Simulation(
        situation=_single_household(2026, block_geoid="090138501001000", bedrooms=2)
    )
    assert float(sim_coventry.calculate("hud_fair_market_rent", 2026)[0]) == 22_380.0


def test_us_round3_territories_branches_multi_household_and_dataset_reconciliation(
    tmp_path,
):
    from policyengine_core.data import Dataset
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.system import system

    # Flat territory transition: state_fips={2025: 66} + state_code={2026: "VI"}
    flat_terr = SimulationBuilder().build_from_variables(
        system,
        {
            "state_fips": {2025: 66},
            "state_code": {2026: "VI"},
            "age": {2025: 30, 2026: 30},
            "bedrooms": {2025: 2, 2026: 2},
        },
    )
    assert int(flat_terr.calculate("state_fips", 2025)[0]) == 66
    assert flat_terr.calculate("state_code", 2025).decode_to_str()[0] == "GU"
    assert int(flat_terr.calculate("state_fips", 2026)[0]) == 78
    assert flat_terr.calculate("state_code", 2026).decode_to_str()[0] == "VI"

    # Post-init territory county_fips="66010" preserves Guam county FMR ($21,180)
    sim_guam = Simulation(
        situation=_single_household(2025, state_code="CA", bedrooms=2)
    )
    sim_guam.set_input("county_fips", 2025, "66010")
    assert float(sim_guam.calculate("hud_fair_market_rent", 2025)[0]) == 21_180.0

    # Unsupported territory AS raises GeographyConflictError cleanly at construction
    with pytest.raises(GeographyConflictError):
        Simulation(situation=_single_household(2025, state_code="AS"))

    # Named branch post-init geography edits keep inherited wages/bedrooms and clear state_code_str
    sim_branch = Simulation(
        situation={
            "people": {"p": {"age": {2025: 30}, "employment_income": {2025: 60_000}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {2025: "CA"},
                    "bedrooms": {2025: 2},
                }
            },
            "families": {"f": {"members": ["p"]}},
            "tax_units": {"t": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
        }
    )
    branch = sim_branch.get_branch("geo_edit")
    _ = branch.calculate("state_income_tax", 2025)
    _ = branch.calculate("hud_fair_market_rent", 2025)
    _ = branch.calculate("state_code_str", 2025)
    branch.set_input("state_code", 2025, "TX")
    assert float(branch.calculate("employment_income", 2025)[0]) == 60_000.0
    assert float(branch.calculate("bedrooms", 2025)[0]) == 2.0
    assert float(branch.calculate("state_income_tax", 2025)[0]) == 0.0
    assert branch.calculate("state_code_str", 2025)[0] == "TX"
    branch.set_input("county_fips", 2025, "06037")
    assert float(branch.calculate("employment_income", 2025)[0]) == 60_000.0
    assert branch.calculate("state_code_str", 2025)[0] == "CA"
    assert branch.calculate("county_fips", 2025)[0] == "06037"
    assert sim_branch.calculate("state_code_str", 2025)[0] == "CA"

    # Unrelated second household setting 2026 geography must not break HH0's carried 2025 NYC geography
    sim_multi = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 30, 2026: 30},
                    "employment_income": {2026: 60_000},
                },
                "p1": {
                    "age": {2025: 30, 2026: 30},
                    "employment_income": {2026: 60_000},
                },
            },
            "households": {
                "h0": {"members": ["p0"], "zip_code": {2025: "10001"}},
                "h1": {"members": ["p1"], "state_code": {2026: "TX"}},
            },
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
        }
    )
    assert sim_multi.calculate("state_code", 2026).decode_to_str().tolist() == [
        "NY",
        "TX",
    ]
    assert sim_multi.calculate("in_nyc", 2026).tolist() == [True, False]

    # Dataset with valid Dallas block_geoid must override stale CA state/county/zip columns
    class SyntheticDallasDataset(Dataset):
        name = "synthetic_dallas_geo_test"
        label = "Synthetic Dallas"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2025
        file_path = tmp_path / "synthetic_dallas.h5"

        def load(self):
            return {
                "person_id": {2025: np.array([1])},
                "person_household_id": {2025: np.array([1])},
                "person_family_id": {2025: np.array([1])},
                "person_tax_unit_id": {2025: np.array([1])},
                "person_spm_unit_id": {2025: np.array([1])},
                "person_marital_unit_id": {2025: np.array([1])},
                "household_id": {2025: np.array([1])},
                "family_id": {2025: np.array([1])},
                "tax_unit_id": {2025: np.array([1])},
                "spm_unit_id": {2025: np.array([1])},
                "marital_unit_id": {2025: np.array([1])},
                "age": {2025: np.array([30])},
                "employment_income": {2025: np.array([60_000.0])},
                "bedrooms": {2025: np.array([2])},
                "household_weight": {2025: np.array([1.0])},
                "block_geoid": {2025: np.array(["481130005021008"])},
                "state_code": {2025: np.array(["CA"])},
                "county": {2025: np.array(["ALAMEDA_COUNTY_CA"])},
                "zip_code": {2025: np.array(["94601"])},
            }

    msim = Microsimulation(dataset=SyntheticDallasDataset())
    assert float(msim.calculate("state_income_tax", 2025).values[0]) == 0.0
    assert float(msim.calculate("hud_fair_market_rent", 2025).values[0]) == 22_608.0


def test_us_round4_carry_mixed_datasets_territories_oxford_and_aliases(tmp_path):
    from policyengine_core.data import Dataset
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.system import system

    # 1. Implicitly carried 2026 updates when 2025 state is edited NY -> TX
    sim_carry = Simulation(
        situation={
            "people": {
                "p": {"age": {2025: 30, 2026: 30}, "employment_income": {2026: 60_000}}
            },
            "households": {"h": {"members": ["p"], "state_code": {2025: "NY"}}},
            "families": {"f": {"members": ["p"]}},
            "tax_units": {"t": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
        }
    )
    assert float(sim_carry.calculate("state_income_tax", 2026)[0]) > 0.0
    sim_carry.set_input("state_code", 2025, "TX")
    assert sim_carry.calculate("state_code_str", 2025)[0] == "TX"
    assert sim_carry.calculate("state_code_str", 2026)[0] == "TX"
    assert float(sim_carry.calculate("state_income_tax", 2026)[0]) == 0.0

    # 2. Mixed dataset: unanchored NYC row preserves NYC county/tax/FMR alongside anchored Dallas row
    class MixedNYCDallasDataset(Dataset):
        name = "mixed_nyc_dallas_geo_test"
        label = "Mixed NYC Dallas"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2025
        file_path = tmp_path / "mixed_nyc_dallas.h5"

        def load(self):
            return {
                "person_id": {2025: np.array([1, 2])},
                "person_household_id": {2025: np.array([1, 2])},
                "person_family_id": {2025: np.array([1, 2])},
                "person_tax_unit_id": {2025: np.array([1, 2])},
                "person_spm_unit_id": {2025: np.array([1, 2])},
                "person_marital_unit_id": {2025: np.array([1, 2])},
                "household_id": {2025: np.array([1, 2])},
                "family_id": {2025: np.array([1, 2])},
                "tax_unit_id": {2025: np.array([1, 2])},
                "spm_unit_id": {2025: np.array([1, 2])},
                "marital_unit_id": {2025: np.array([1, 2])},
                "age": {2025: np.array([30, 30])},
                "employment_income": {2025: np.array([60_000.0, 60_000.0])},
                "bedrooms": {2025: np.array([2, 2])},
                "household_weight": {2025: np.array([1.0, 1.0])},
                "block_geoid": {2025: np.array(["", "481130005021008"])},
                "state_fips": {2025: np.array([36, 6], dtype=np.int32)},
                "county": {2025: np.array(["NEW_YORK_COUNTY_NY", "ALAMEDA_COUNTY_CA"])},
                "zip_code": {2025: np.array(["10001", "94601"])},
                "in_nyc": {2025: np.array([True, False])},
            }

    msim_mixed = Microsimulation(dataset=MixedNYCDallasDataset())
    assert msim_mixed.calculate("county_fips", 2025).values.tolist() == [
        "36061",
        "48113",
    ]
    assert msim_mixed.calculate("in_nyc", 2025).values.tolist() == [True, False]
    assert (
        float(msim_mixed.calculate("hud_fair_market_rent", 2025).values[0]) == 30_960.0
    )
    assert (
        float(msim_mixed.calculate("hud_fair_market_rent", 2025).values[1]) == 22_608.0
    )

    # 3a. Mixed 2-household 2025 situation: Chicago ZIP 60601 + Guam county 66010
    sim_chi_gu = Simulation(
        situation={
            "people": {"p0": {"age": {2025: 30}}, "p1": {"age": {2025: 30}}},
            "households": {
                "h0": {"members": ["p0"], "zip_code": {2025: "60601"}},
                "h1": {
                    "members": ["p1"],
                    "county_fips": {2025: "66010"},
                    "bedrooms": {2025: 2},
                },
            },
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
        }
    )
    assert sim_chi_gu.calculate("state_code_str", 2025).tolist() == ["IL", "GU"]
    assert float(sim_chi_gu.calculate("hud_fair_market_rent", 2025)[1]) == 21_180.0

    # 3b. Flat CA 2025 -> VI 2026 clears Alameda block in 2026
    flat_ca_vi = SimulationBuilder().build_from_variables(
        system,
        {
            "state_code": {2025: "CA", 2026: "VI"},
            "age": {2025: 30, 2026: 30},
            "bedrooms": {2025: 2, 2026: 2},
        },
    )
    assert flat_ca_vi.calculate("state_code_str", 2026)[0] == "VI"
    assert flat_ca_vi.calculate("block_geoid", 2026)[0] == ""
    assert flat_ca_vi.calculate("county_fips", 2026)[0] == ""

    # 3c. Post-init reapplying compatible state_code="GU" preserves Guam county 66010 FMR
    sim_gu_re = Simulation(
        situation=_single_household(
            2025, state_code="GU", county_fips="66010", bedrooms=2
        )
    )
    sim_gu_re.set_input("state_code", 2025, "GU")
    assert sim_gu_re.calculate("county_fips", 2025)[0] == "66010"
    assert float(sim_gu_re.calculate("hud_fair_market_rent", 2025)[0]) == 21_180.0

    # 3d. Legacy dataset with state_fips=60 (AS) and no block column rejected at construction
    class LegacyASDataset(Dataset):
        name = "legacy_as_geo_test"
        label = "Legacy AS"
        data_format = Dataset.TIME_PERIOD_ARRAYS
        time_period = 2025
        file_path = tmp_path / "legacy_as.h5"

        def load(self):
            return {
                "person_id": {2025: np.array([1])},
                "person_household_id": {2025: np.array([1])},
                "person_family_id": {2025: np.array([1])},
                "person_tax_unit_id": {2025: np.array([1])},
                "person_spm_unit_id": {2025: np.array([1])},
                "person_marital_unit_id": {2025: np.array([1])},
                "household_id": {2025: np.array([1])},
                "family_id": {2025: np.array([1])},
                "tax_unit_id": {2025: np.array([1])},
                "spm_unit_id": {2025: np.array([1])},
                "marital_unit_id": {2025: np.array([1])},
                "age": {2025: np.array([30])},
                "household_weight": {2025: np.array([1.0])},
                "state_fips": {2025: np.array([60], dtype=np.int32)},
            }

    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=LegacyASDataset())

    # 4. Exact CT town-level FMR: Oxford 090093461011001 FY2026 4BR = $34,368 ($2,864/mo)
    sim_oxford = Simulation(
        situation=_single_household(2026, block_geoid="090093461011001", bedrooms=4)
    )
    assert float(sim_oxford.calculate("hud_fair_market_rent", 2026)[0]) == 34_368.0

    # 5. Flat state_code="AS" raises GeographyConflictError; post-init "California" alias works
    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_variables(
            system, {"age": {2025: 30}, "state_code": {2025: "AS"}}
        )
    sim_alias = Simulation(situation=_single_household(2025, state_code="TX"))
    sim_alias.set_input("state_code", 2025, "California")
    assert sim_alias.calculate("state_code_str", 2025)[0] == "CA"


def test_us_round5_multi_hh_carry_scalar_axis_dataset_and_aliases():
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from spm_calculator.errors import SPMInputError

    from policyengine_us import CountryTaxBenefitSystem, Microsimulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    # 1. Multi-HH inferred carry updates on post-init set_input while preserving explicit HH1 2026
    sim_carry = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {2025: "NY"}},
                "h1": {"members": ["p1"], "state_code": {2025: "IL", 2026: "CA"}},
            },
        }
    )
    before_2026 = sim_carry.calculate("state_income_tax", 2026).copy()
    sim_carry.set_input("state_code", 2025, ["TX", "IL"])
    after_2026 = sim_carry.calculate("state_income_tax", 2026)
    assert float(after_2026[0]) == 0.0
    assert float(after_2026[1]) == pytest.approx(float(before_2026[1]))

    # 2. Scalar geography applies to default_period (2025), NOT merged into explicit 2026
    sim_scalar = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                }
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": "NY",
                    "zip_code": {2026: "10001"},
                }
            },
        },
        default_input_period=2025,
    )
    assert sim_scalar.calculate("state_code", 2025).decode_to_str()[0] == "NY"
    assert float(sim_scalar.calculate("state_income_tax", 2025)[0]) == pytest.approx(
        2695.0, abs=5.0
    )

    # 3. Direct SimulationBuilder.build_from_dict with conflicting block + state_fips axis
    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_dict(
            CountryTaxBenefitSystem(),
            {
                "people": {
                    "p": {"age": {2025: 35}, "employment_income": {2025: 60_000}}
                },
                "tax_units": {"t": {"members": ["p"]}},
                "families": {"f": {"members": ["p"]}},
                "spm_units": {"s": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
                "households": {
                    "h": {"members": ["p"], "block_geoid": {2025: "060371011101000"}}
                },
                "axes": [
                    [
                        {
                            "name": "state_fips",
                            "period": 2025,
                            "count": 2,
                            "min": 36,
                            "max": 48,
                        }
                    ]
                ],
            },
        )

    # 4. Multi-year US dataset carries Dallas block over stale 2026 NY cols, and
    #    warmed Microsimulation.set_input("block_geoid", ...) refreshes county/FMR/NYC tax
    def _single_ds(year, hh_cols):
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [60_000.0],
                }
            ),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], **hh_cols}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    d25 = _single_ds(
        2025,
        {
            "block_geoid": ["481130005021008"],
            "state_fips": [36],
            "zip_code": ["10001"],
            "bedrooms": [2],
        },
    )
    d26 = _single_ds(
        2026,
        {"state_fips": [36], "zip_code": ["10001"], "bedrooms": [2]},
    )
    ms_multi = Microsimulation(dataset=USMultiYearDataset(datasets=[d25, d26]))
    assert float(ms_multi.calculate("state_income_tax", 2026).values[0]) == 0.0
    assert float(ms_multi.calculate("nyc_income_tax", 2026).values[0]) == 0.0

    # Newly introduced NY ZIP + in_nyc in 2026 (absent in 2025) acts as move evidence.
    d26_move = _single_ds(
        2026,
        {"state_fips": [36], "zip_code": ["10001"], "in_nyc": [True], "bedrooms": [2]},
    )
    ms_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _single_ds(
                    2025,
                    {
                        "block_geoid": ["481130005021008"],
                        "state_fips": [36],
                        "bedrooms": [2],
                    },
                ),
                d26_move,
            ]
        )
    )
    assert float(ms_move.calculate("state_income_tax", 2026).values[0]) > 0.0
    assert float(ms_move.calculate("nyc_income_tax", 2026).values[0]) > 0.0

    ms_warm = Microsimulation(dataset=d25)
    fmr_dallas = float(ms_warm.calculate("hud_fair_market_rent", 2025).values[0])
    ms_warm.set_input("block_geoid", 2025, "360610058001000")
    assert ms_warm.calculate("county_fips", 2025).values[0] == "36061"
    assert float(ms_warm.calculate("hud_fair_market_rent", 2025).values[0]) > fmr_dallas
    assert float(ms_warm.calculate("nyc_income_tax", 2025).values[0]) > 1_000.0

    # 5. County-only American Samoa dataset rejected at construction
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_single_ds(2025, {"county_fips": ["60010"]}))

    # 6. Mixed dataset preserves non-text int county_fips=36061 on unanchored row for SPM check
    d_mix = USSingleYearDataset(
        time_period=2025,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_family_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [35, 35],
                "employment_income": [60_000.0, 60_000.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "block_geoid": ["", "481130005021008"],
                "county_fips": pd.Series([36061, "06037"], dtype=object),
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
    )
    ms_mix = Microsimulation(dataset=d_mix)
    assert ms_mix.calculate("county_fips", 2025).values[0] == 36061
    assert ms_mix.calculate("county_fips", 2025).values[1] == "48113"
    with pytest.raises(SPMInputError) as spm_err:
        ms_mix.calculate("spm_unit_spm_threshold", 2025)
    assert spm_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    # 7. Flat state aliases ("California", "ca") succeed and mismatched set_input array raises ValueError
    sys = CountryTaxBenefitSystem()
    for alias in ("California", "ca"):
        sim_flat = SimulationBuilder().build_from_variables(
            sys, {"state_code": {2026: alias}, "age": {2026: 35}}
        )
        assert sim_flat.calculate("state_code", 2026).decode_to_str()[0] == "CA"
    with pytest.raises(ValueError, match="Expected 1 value"):
        sim_scalar.set_input("state_code", 2025, ["NY", "TX"])


def test_us_round6_axes_subsample_blank_intervening_null_branch_and_territories():
    import pandas as pd

    from policyengine_us import Microsimulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _us_2hh(year, hh_cols, weights=None):
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 2],
                    "person_tax_unit_id": [1, 2],
                    "person_family_id": [1, 2],
                    "person_spm_unit_id": [1, 2],
                    "person_marital_unit_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [60_000.0, 60_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "household_weight": weights or [0.0, 1.0],
                    "bedrooms": [2, 2],
                    **hh_cols,
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
            family=pd.DataFrame({"family_id": [1, 2]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    # 1. Earnings axis expands inferred carry slots across all copies
    s_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "state_code": {2025: "NY"},
                    "bedrooms": {2025: 2, 2026: 2},
                },
                "h1": {
                    "members": ["p1"],
                    "state_code": {2025: "IL", 2026: "CA"},
                    "bedrooms": {2025: 2, 2026: 2},
                },
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": 2025,
                        "count": 2,
                        "min": 60_000,
                        "max": 61_000,
                    }
                ]
            ],
        }
    )
    _ = s_ax.calculate("state_income_tax", 2026)
    s_ax.set_input("state_code", 2025, ["TX", "IL", "TX", "IL"])
    t_ax = s_ax.calculate("state_income_tax", 2026)
    fmr_ax = s_ax.calculate("hud_fair_market_rent", 2026)
    assert float(t_ax[0]) == 0.0 and float(t_ax[2]) == 0.0
    assert float(fmr_ax[0]) == pytest.approx(float(fmr_ax[2]))

    # 2. Subsampling preserves inferred carry slot on retained row
    d25_s = _us_2hh(2025, {"block_geoid": ["481130005021008", "360610058001000"]})
    d26_s = _us_2hh(2026, {"block_geoid": ["060371011101000", ""]})
    ms_sub = Microsimulation(dataset=USMultiYearDataset(datasets=[d25_s, d26_s]))
    _ = ms_sub.calculate("state_income_tax", 2026)
    ms_sub.subsample(1)
    ms_sub.set_input("block_geoid", 2025, ["481130005021008"])
    assert float(ms_sub.calculate("state_income_tax", 2026).values[0]) == 0.0
    assert float(ms_sub.calculate("nyc_income_tax", 2026).values[0]) == 0.0
    assert float(ms_sub.calculate("hud_fair_market_rent", 2026).values[0]) == 23_172.0

    # 3. Blank intervening year (2026) carries 2025 edit while stopping at explicit 2027 NY
    s_blank = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35, 2027: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000, 2027: 60_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35, 2027: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000, 2027: 60_000},
                },
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {2027: "NY"}},
                "h1": {"members": ["p1"], "state_code": {2025: "CA", 2026: "IL"}},
            },
        }
    )
    _ = s_blank.calculate("state_income_tax", 2026)
    s_blank.set_input("state_code", 2025, ["TX", "CA"])
    assert float(s_blank.calculate("state_income_tax", 2026)[0]) == 0.0
    assert s_blank.calculate("state_code", 2027).decode_to_str()[0] == "NY"

    # 4. Null/NaN/NA in 2026 block_geoid still carries 2025 Dallas block over stale NY cols
    for null_val in (None, float("nan"), pd.NA):
        d25_n = USSingleYearDataset(
            time_period=2025,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [60_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "block_geoid": ["481130005021008"],
                    "state_fips": [36],
                    "zip_code": ["10001"],
                    "bedrooms": [2],
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )
        d26_n = USSingleYearDataset(
            time_period=2026,
            person=d25_n.person.copy(),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "block_geoid": pd.Series([null_val], dtype=object),
                    "state_fips": [36],
                    "zip_code": ["10001"],
                    "bedrooms": [2],
                }
            ),
            tax_unit=d25_n.tax_unit.copy(),
            family=d25_n.family.copy(),
            spm_unit=d25_n.spm_unit.copy(),
            marital_unit=d25_n.marital_unit.copy(),
        )
        ms_n = Microsimulation(dataset=USMultiYearDataset(datasets=[d25_n, d26_n]))
        assert float(ms_n.calculate("state_income_tax", 2026).values[0]) == 0.0
        assert float(ms_n.calculate("nyc_income_tax", 2026).values[0]) == 0.0

    # 5. Child branch shadows parent zip_code & in_nyc without mutating parent
    d25_br = _us_2hh(
        2025,
        {
            "block_geoid": ["", "481130005021008"],
            "state_fips": [36, 48],
            "zip_code": ["10001", "75201"],
            "in_nyc": [True, False],
        },
        weights=[1.0, 1.0],
    )
    ms_br = Microsimulation(dataset=d25_br)
    br = ms_br.get_branch("dallas")
    br.set_input("block_geoid", 2025, ["481130005021008", "481130005021008"])
    assert br.calculate("zip_code", 2025).values[0] == "75201"
    assert float(br.calculate("nyc_income_tax", 2025).values[0]) == 0.0
    assert bool(ms_br.calculate("in_nyc", 2025).values[0]) is True

    # 6. County-only territory datasets derive state_fips; AS block_geoid rejected;
    #    GU survives 2026 state_fips axis & warmed NY->GU carry edit
    d_gu = USSingleYearDataset(
        time_period=2025,
        person=d25_n.person.copy(),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "county_fips": ["66010"],
                "bedrooms": [2],
            }
        ),
        tax_unit=d25_n.tax_unit.copy(),
        family=d25_n.family.copy(),
        spm_unit=d25_n.spm_unit.copy(),
        marital_unit=d25_n.marital_unit.copy(),
    )
    ms_gu = Microsimulation(dataset=d_gu)
    assert float(ms_gu.calculate("state_income_tax", 2025).values[0]) == 0.0
    assert float(ms_gu.calculate("hud_fair_market_rent", 2025).values[0]) == 21_180.0

    d_as_blk = USSingleYearDataset(
        time_period=2025,
        person=d25_n.person.copy(),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "block_geoid": ["600100001001000"],
                "bedrooms": [2],
            }
        ),
        tax_unit=d25_n.tax_unit.copy(),
        family=d25_n.family.copy(),
        spm_unit=d25_n.spm_unit.copy(),
        marital_unit=d25_n.marital_unit.copy(),
    )
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=d_as_blk)

    s_gu_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"]},
                "h1": {"members": ["p1"], "state_code": {2025: "GU"}},
            },
            "axes": [
                [
                    {
                        "name": "state_fips",
                        "period": 2026,
                        "count": 2,
                        "min": 36,
                        "max": 48,
                    }
                ]
            ],
        }
    )
    gu_taxes = s_gu_ax.calculate("state_income_tax", 2025)
    assert float(gu_taxes[1]) == 0.0 and float(gu_taxes[3]) == 0.0

    for warm in (False, True):
        s_ng = Simulation(
            situation={
                "people": {
                    "p0": {
                        "age": {2025: 35, 2026: 35},
                        "employment_income": {2025: 60_000, 2026: 60_000},
                    },
                    "p1": {
                        "age": {2025: 35, 2026: 35},
                        "employment_income": {2025: 60_000, 2026: 60_000},
                    },
                },
                "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
                "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
                "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
                "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
                "households": {
                    "h0": {"members": ["p0"], "state_code": {2025: "NY"}},
                    "h1": {"members": ["p1"], "state_code": {2025: "IL", 2026: "CA"}},
                },
            }
        )
        if warm:
            _ = s_ng.calculate("state_income_tax", 2026)
        s_ng.set_input("state_code", 2025, ["GU", "IL"])
        t26 = s_ng.calculate("state_income_tax", 2026)
        assert float(t26[0]) == 0.0 and float(t26[1]) > 1_000.0


def test_us_round7_territory_carry_as_county_enum_axis_and_mixed_list():
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from spm_calculator.errors import SPMInputError

    from policyengine_us import CountryTaxBenefitSystem, Microsimulation
    from policyengine_us.data.dataset_schema import USSingleYearDataset

    # 1. Territory carry preserves another household's explicit 2026 MP county 69110
    s_mp = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
                "p1": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2025: 60_000, 2026: 60_000},
                },
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "state_code": {2025: "NY"},
                    "bedrooms": {2025: 2, 2026: 2},
                },
                "h1": {
                    "members": ["p1"],
                    "state_code": {2025: "IL"},
                    "county_fips": {2026: "69110"},
                    "bedrooms": {2025: 2, 2026: 2},
                },
            },
        }
    )
    s_mp.set_input("county_fips", 2025, ["66010", "17031"])
    assert s_mp.calculate("county_fips", 2026).tolist() == ["66010", "69110"]
    assert float(s_mp.calculate("hud_fair_market_rent", 2026)[1]) == 11_580.0

    # 2. Legacy county=["EASTERN_DISTRICT_AS"] rejected at construction
    d_as_enum = USSingleYearDataset(
        time_period=2025,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_tax_unit_id": [1],
                "person_family_id": [1],
                "person_spm_unit_id": [1],
                "person_marital_unit_id": [1],
                "age": [35],
                "employment_income": [60_000.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "county": ["EASTERN_DISTRICT_AS"],
                "bedrooms": [2],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        family=pd.DataFrame({"family_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
    )
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=d_as_enum)

    # 3. HH0 Guam 2025 + 2026 state_fips axis does not conflict with HH1 IL 2025
    sit_gu_il = {
        "people": {
            "p0": {
                "age": {2025: 35, 2026: 35},
                "employment_income": {2025: 60_000, 2026: 60_000},
            },
            "p1": {
                "age": {2025: 35, 2026: 35},
                "employment_income": {2025: 60_000, 2026: 60_000},
            },
        },
        "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
        "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
        "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
        "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        "households": {
            "h0": {
                "members": ["p0"],
                "state_fips": {2025: 66},
                "county_fips": {2025: "66010"},
                "bedrooms": {2025: 2, 2026: 2},
            },
            "h1": {
                "members": ["p1"],
                "state_code": {2025: "IL"},
                "bedrooms": {2025: 2, 2026: 2},
            },
        },
        "axes": [
            [{"name": "state_fips", "period": 2026, "count": 2, "min": 36, "max": 48}]
        ],
    }
    for s_obj in (
        Simulation(situation=sit_gu_il),
        SimulationBuilder().build_from_dict(CountryTaxBenefitSystem(), sit_gu_il),
    ):
        t25 = s_obj.calculate("state_income_tax", 2025)
        assert float(t25[0]) == 0.0 and float(t25[2]) == 0.0
        assert float(t25[1]) == pytest.approx(2828.93, abs=5.0)
        assert float(t25[3]) == pytest.approx(2828.93, abs=5.0)

    # 4. Mixed Python list [36061, "48113"] in set_input still triggers SPM_GEOGRAPHY_REQUIRED
    s_mix = Simulation(
        situation={
            "people": {"p0": {"age": {2025: 35}}, "p1": {"age": {2025: 35}}},
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {2025: "NY"}},
                "h1": {"members": ["p1"], "state_code": {2025: "TX"}},
            },
        }
    )
    s_mix.set_input("county_fips", 2025, [36061, "48113"])
    with pytest.raises(SPMInputError) as spm_err:
        s_mix.calculate("spm_unit_spm_threshold", 2025)
    assert spm_err.value.code == "SPM_GEOGRAPHY_REQUIRED"


def test_us_round8_territory_axis_carry_and_flat_mixed_county():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import CountryTaxBenefitSystem
    from spm_calculator.errors import SPMInputError

    # 1. 2026 territory axis [66, 69] on HH0 keeps HH1 USVI 78030 in 2026
    sit_ax = {
        "people": {
            "p0": {"age": {2025: 35, 2026: 35}, "employment_income": {2026: 50_000}},
            "p1": {"age": {2025: 35, 2026: 35}, "employment_income": {2026: 50_000}},
        },
        "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
        "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
        "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
        "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        "households": {
            "h0": {"members": ["p0"], "state_fips": {2025: 66}},
            "h1": {"members": ["p1"], "county_fips": {2025: "78030"}},
        },
        "axes": [
            [{"name": "state_fips", "period": 2026, "count": 2, "min": 66, "max": 69}]
        ],
    }
    s_ax = Simulation(situation=sit_ax)
    assert s_ax.calculate("state_fips", 2026).tolist() == [66, 78, 69, 78]
    tax_ax = s_ax.calculate("state_income_tax", 2026)
    assert float(tax_ax[1]) == 0.0 and float(tax_ax[3]) == 0.0

    sb_ax = SimulationBuilder().build_from_entities(CountryTaxBenefitSystem(), sit_ax)
    assert sb_ax.calculate("state_fips", 2026).tolist() == [66, 78, 69, 78]
    tax_sb = sb_ax.calculate("state_income_tax", 2026)
    assert float(tax_sb[1]) == 0.0 and float(tax_sb[3]) == 0.0

    # 2. Territory-only multi-HH carries HH1 USVI county_fips="78030" into 2026
    s_terr = Simulation(
        situation={
            "people": {
                "p0": {"age": {2025: 35, 2026: 35}},
                "p1": {"age": {2025: 35, 2026: 35}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "county_fips": {2025: "66010", 2026: "69110"},
                    "bedrooms": {2026: 2},
                },
                "h1": {
                    "members": ["p1"],
                    "county_fips": {2025: "78030"},
                    "bedrooms": {2026: 2},
                },
            },
        }
    )
    assert s_terr.calculate("county_fips", 2026).tolist() == ["69110", "78030"]
    assert float(s_terr.calculate("hud_fair_market_rent", 2026)[1]) == pytest.approx(
        17_604.0, abs=10.0
    )

    # 3. Flat mixed list county_fips=[36061, "48113"] raises SPM_GEOGRAPHY_REQUIRED
    flat_mix = {"age": {2025: [35, 35]}, "county_fips": {2025: [36061, "48113"]}}
    s_flat_mix = Simulation(situation=flat_mix)
    with pytest.raises(SPMInputError) as flat_err:
        s_flat_mix.calculate("spm_unit_spm_threshold", 2025)
    assert flat_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    sb_flat_mix = SimulationBuilder().build_from_variables(
        CountryTaxBenefitSystem(), flat_mix
    )
    with pytest.raises(SPMInputError) as sb_err:
        sb_flat_mix.calculate("spm_unit_spm_threshold", 2025)
    assert sb_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    # 4. Flat blank later state_code / block_geoid carries prior-year geography
    s_blank_st = Simulation(
        situation={
            "age": {2025: [35, 35], 2026: [35, 35]},
            "state_code": {2025: ["NY", "CA"], 2026: ["", "TX"]},
        }
    )
    assert s_blank_st.calculate("state_code_str", 2026).tolist() == ["NY", "TX"]

    s_blank_bg = Simulation(
        situation={
            "age": {2025: [35, 35], 2026: [35, 35]},
            "block_geoid": {
                2025: ["360610001001000", "060014001001000"],
                2026: ["", "481130001001000"],
            },
        }
    )
    assert s_blank_bg.calculate("state_code_str", 2026).tolist() == ["NY", "TX"]


def test_us_round9_entity_blank_carry_flat_no_geo_and_direct_spm_isolation():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import CountryTaxBenefitSystem
    from spm_calculator.errors import SPMInputError

    # 1. Entity blank/None later year carries prior TX (not California 06001)
    for blank_val in ("", None):
        sit_blank = {
            "people": {
                "p": {
                    "age": {2025: 35, 2026: 35},
                    "employment_income": {2026: 60_000},
                }
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "bedrooms": {2026: 2},
                    "state_code": {2025: "TX", 2026: blank_val},
                }
            },
        }
        s_ent = Simulation(situation=sit_blank)
        assert s_ent.calculate("county_fips", 2026)[0] == "48001"
        assert float(s_ent.calculate("state_income_tax", 2026)[0]) == 0.0
        assert float(s_ent.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
            13_404.0, abs=10.0
        )

        sb_ent = SimulationBuilder().build_from_entities(
            CountryTaxBenefitSystem(), sit_blank
        )
        assert sb_ent.calculate("county_fips", 2026)[0] == "48001"
        assert float(sb_ent.calculate("state_income_tax", 2026)[0]) == 0.0

    # 2. Direct flat build with non-text county_fips does NOT pollute shared system
    shared_tbs = CountryTaxBenefitSystem()
    text_input = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: ["36061", "48113"]},
    }
    bad_input = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: [36061, "48113"]},
    }
    sim_pre = SimulationBuilder().build_from_variables(shared_tbs, text_input)
    sim_bad = SimulationBuilder().build_from_variables(shared_tbs, bad_input)
    sim_post = SimulationBuilder().build_from_variables(shared_tbs, text_input)

    with pytest.raises(SPMInputError) as bad_err:
        sim_bad.calculate("spm_unit_spm_threshold", 2025)
    assert bad_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    pre_vals = sim_pre.calculate("spm_unit_spm_threshold", 2025)
    post_vals = sim_post.calculate("spm_unit_spm_threshold", 2025)
    assert float(pre_vals[0]) == pytest.approx(22_090.94, abs=5.0)
    assert float(pre_vals[1]) == pytest.approx(20_728.90, abs=5.0)
    assert float(post_vals[0]) == pytest.approx(22_090.94, abs=5.0)
    assert float(post_vals[1]) == pytest.approx(20_728.90, abs=5.0)

    # 3. Flat US household without geography anchors to default CA block
    flat_no_geo = {"age": {2025: 35}}
    s_flat = Simulation(situation=flat_no_geo)
    assert s_flat.calculate("block_geoid", 2025)[0] == "060014001001009"
    assert s_flat.calculate("zcta", 2025)[0] == "94704"
    assert s_flat.calculate("place_fips", 2025)[0] == "53000"
    assert s_flat.calculate("school_district", 2025)[0] == "0628050"

    sb_flat = SimulationBuilder().build_from_variables(
        CountryTaxBenefitSystem(), flat_no_geo
    )
    assert sb_flat.calculate("block_geoid", 2025)[0] == "060014001001009"
    assert sb_flat.calculate("zcta", 2025)[0] == "94704"


def test_us_round10_guam_blank_carry_block_blank_prealloc_spm_and_flat_empty_block():
    from policyengine_core.simulations.simulation import Simulation as CoreSimulation
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import CountryTaxBenefitSystem
    from spm_calculator.errors import SPMInputError

    # 1a. Guam state_code={2025:"GU", 2026:""} stays Guam in 2026 ($0 state tax, $0 FMR)
    sit_gu = {
        "people": {
            "p": {"age": {2025: 35, 2026: 35}, "employment_income": {2026: 60_000}}
        },
        "tax_units": {"t": {"members": ["p"]}},
        "families": {"f": {"members": ["p"]}},
        "spm_units": {"s": {"members": ["p"]}},
        "marital_units": {"m": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "bedrooms": {2026: 2},
                "state_code": {2025: "GU", 2026: ""},
            }
        },
    }
    for sim_g in (
        Simulation(situation=sit_gu),
        SimulationBuilder().build_from_entities(CountryTaxBenefitSystem(), sit_gu),
    ):
        assert int(sim_g.calculate("state_fips", 2026)[0]) == 66
        assert float(sim_g.calculate("state_income_tax", 2026)[0]) == 0.0
        assert float(sim_g.calculate("hud_fair_market_rent", 2026)[0]) == 0.0

    # 1b. Guam county_fips={2025:"66010", 2026:None} keeps 66010 and $19,068 FMR in 2026
    sit_gu_cf = {
        "people": {"p": {"age": {2025: 35, 2026: 35}}},
        "tax_units": {"t": {"members": ["p"]}},
        "families": {"f": {"members": ["p"]}},
        "spm_units": {"s": {"members": ["p"]}},
        "marital_units": {"m": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "bedrooms": {2026: 2},
                "county_fips": {2025: "66010", 2026: None},
            }
        },
    }
    for sim_cf in (
        Simulation(situation=sit_gu_cf),
        SimulationBuilder().build_from_entities(CountryTaxBenefitSystem(), sit_gu_cf),
    ):
        assert sim_cf.calculate("county_fips", 2026)[0] == "66010"
        assert float(
            sim_cf.calculate("hud_fair_market_rent", 2026)[0]
        ) == pytest.approx(19_068.0, abs=10.0)

    # 2. Blank later-year block_geoid={2025:"480019501001000", 2026:""} carries TX on direct builder
    sit_blk = {
        "people": {
            "p": {"age": {2025: 35, 2026: 35}, "employment_income": {2026: 60_000}}
        },
        "tax_units": {"t": {"members": ["p"]}},
        "families": {"f": {"members": ["p"]}},
        "spm_units": {"s": {"members": ["p"]}},
        "marital_units": {"m": {"members": ["p"]}},
        "households": {
            "h": {
                "members": ["p"],
                "bedrooms": {2026: 2},
                "block_geoid": {2025: "480019501001000", 2026: ""},
            }
        },
    }
    sb_blk = SimulationBuilder().build_from_entities(CountryTaxBenefitSystem(), sit_blk)
    assert sb_blk.calculate("county_fips", 2026)[0] == "48001"
    assert float(sb_blk.calculate("state_income_tax", 2026)[0]) == 0.0
    assert float(sb_blk.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
        13_404.0, abs=10.0
    )

    # 3. Preallocated CoreSimulation with non-text county_fips does NOT contaminate shared_tbs
    shared_tbs = CountryTaxBenefitSystem()
    good_in = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: ["36061", "48113"]},
    }
    bad_in = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: [36061, "48113"]},
    }
    prealloc = CoreSimulation(
        tax_benefit_system=shared_tbs, populations=shared_tbs.instantiate_entities()
    )
    sim_bad = SimulationBuilder().build_from_variables(
        shared_tbs, bad_in, simulation=prealloc
    )
    with pytest.raises(SPMInputError) as bad_err:
        sim_bad.calculate("spm_unit_spm_threshold", 2025)
    assert bad_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    sim_good = SimulationBuilder().build_from_variables(shared_tbs, good_in)
    good_vals = sim_good.calculate("spm_unit_spm_threshold", 2025)
    assert float(good_vals[0]) == pytest.approx(22_090.94, abs=5.0)
    assert float(good_vals[1]) == pytest.approx(20_728.90, abs=5.0)

    # 4. Flat empty/None block_geoid anchors to default CA block 060014001001009
    for blk_val in ("", None):
        s_emp = Simulation(
            situation={"age": {2025: 35}, "block_geoid": {2025: blk_val}}
        )
        assert s_emp.calculate("block_geoid", 2025)[0] == "060014001001009"


def test_us_round11_legacy_gu_to_ny_carry_prealloc_us_spm_and_flat_null_in_nyc():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import CountryTaxBenefitSystem
    from spm_calculator.errors import SPMInputError

    # 1. Legacy dataset Guam 2024 -> NY 2025 -> omitted geo 2026 keeps NY ($2,643 tax), not Guam
    def _mk_legacy(year, hh_extra):
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "person_household_id": [1],
                    "age": [35.0],
                    "employment_income": [60_000.0],
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], **hh_extra}
            ),
        )

    ds_move = USMultiYearDataset(
        datasets=[
            _mk_legacy(2024, {"state_fips": [66], "county_fips": ["66010"]}),
            _mk_legacy(2025, {"state_fips": [36], "county_fips": ["36061"]}),
            _mk_legacy(2026, {}),
        ]
    )
    ms_move = Microsimulation(dataset=ds_move)
    assert int(ms_move.calculate("state_fips", 2026).values[0]) == 36
    assert str(ms_move.calculate("county_fips", 2026).values[0]) == "36061"
    assert float(
        ms_move.calculate("state_income_tax", 2026).values[0]
    ) == pytest.approx(2_643.0, abs=5.0)
    assert float(ms_move.calculate("nyc_income_tax", 2026).values[0]) == pytest.approx(
        1_715.49, abs=5.0
    )

    # 2. Preallocated policyengine_us.Simulation with non-text county_fips does NOT contaminate shared_tbs
    shared_tbs = CountryTaxBenefitSystem()
    good_in = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: ["36061", "48113"]},
    }
    bad_in = {
        "age": {2025: [35, 35]},
        "state_code": {2025: ["NY", "TX"]},
        "county_fips": {2025: [36061, "48113"]},
    }
    prealloc_us = Simulation(situation={"age": {2025: 35}})
    prealloc_us.tax_benefit_system = shared_tbs
    sim_bad = SimulationBuilder().build_from_variables(
        shared_tbs, bad_in, simulation=prealloc_us
    )
    with pytest.raises(SPMInputError) as bad_err:
        sim_bad.calculate("spm_unit_spm_threshold", 2025)
    assert bad_err.value.code == "SPM_GEOGRAPHY_REQUIRED"

    sim_good = SimulationBuilder().build_from_variables(shared_tbs, good_in)
    good_vals = sim_good.calculate("spm_unit_spm_threshold", 2025)
    assert float(good_vals[0]) == pytest.approx(22_090.94, abs=5.0)
    assert float(good_vals[1]) == pytest.approx(20_728.90, abs=5.0)

    # 3. Flat block_geoid="360610001001000" + in_nyc=None works cleanly ($1,715.49 NYC tax)
    flat_null_nyc = {
        "age": {2025: 35},
        "employment_income": {2025: 60_000},
        "block_geoid": {2025: "360610001001000"},
        "in_nyc": None,
    }
    for s_nyc in (
        Simulation(situation=flat_null_nyc),
        SimulationBuilder().build_from_variables(
            CountryTaxBenefitSystem(), flat_null_nyc
        ),
    ):
        assert bool(s_nyc.calculate("in_nyc", 2025)[0]) is True
        assert float(s_nyc.calculate("nyc_income_tax", 2025)[0]) == pytest.approx(
            1_715.49, abs=1.0
        )

    # 4. Round-13: 3-digit CPS county_fips ("061") carries forward to 2026 Manhattan,
    #    and reading 2024 county_str on a Guam->NY->TX dataset does NOT corrupt 2026 TX county/FMR.
    ds_cps3 = USMultiYearDataset(
        datasets=[
            _mk_legacy(2024, {"state_fips": [66], "county_fips": ["66010"]}),
            _mk_legacy(2025, {"state_fips": [36], "county_fips": ["061"]}),
            _mk_legacy(2026, {}),
        ]
    )
    ms_cps3 = Microsimulation(dataset=ds_cps3)
    assert str(ms_cps3.calculate("county_fips", 2026).values[0]) == "36061"
    assert float(ms_cps3.calculate("nyc_income_tax", 2026).values[0]) == pytest.approx(
        1_715.49, abs=5.0
    )

    def _mk_tx_legacy(year: int, hh_extra: dict) -> USSingleYearDataset:
        return _mk_legacy(year, {"bedrooms": [2], **hh_extra})

    for warm in (False, True):
        ms_tx = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_tx_legacy(2024, {"state_fips": [66], "county_fips": ["66010"]}),
                    _mk_tx_legacy(2025, {"state_fips": [36], "county_fips": ["36061"]}),
                    _mk_tx_legacy(2026, {"state_fips": [48]}),
                ]
            )
        )
        if warm:
            ms_tx.calculate("county_str", 2024)
        assert int(ms_tx.calculate("state_fips", 2026).values[0]) == 48
        assert str(ms_tx.calculate("county_fips", 2026).values[0]) == "48001"
        assert float(
            ms_tx.calculate("hud_fair_market_rent", 2026).values[0]
        ) == pytest.approx(13_404.0, abs=10.0)

    # 5. Round-14: MD county cache read-order isolation, 1-2 digit CPS county_fips carry,
    #    multi-hh partial blank carry, no NY resurrection across TX, GU re-apply & CA->GU move
    def _mk_md(yr: int, fips: str, cname: str) -> USSingleYearDataset:
        blk = resolve_block_geoid({"county_fips": fips}).block_geoid
        return _mk_legacy(
            yr,
            {
                "state_fips": [24],
                "county_fips": [fips],
                "county": [cname],
                "block_geoid": [blk],
            },
        )

    for warm in (False, True):
        ms_md = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_md(2025, "24001", "ALLEGANY_COUNTY_MD"),
                    _mk_md(2026, "24031", "MONTGOMERY_COUNTY_MD"),
                ]
            )
        )
        if warm:
            ms_md.calculate("county_str", 2025)
        assert (
            str(ms_md.calculate("county_str", 2026).values[0]) == "MONTGOMERY_COUNTY_MD"
        )
        assert float(
            ms_md.calculate("md_flat_rate_county_tax", 2026).values[0]
        ) == pytest.approx(1_708.80, abs=2.0)

    for short_cf in ("61", 61):
        ms_short = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_legacy(2024, {"state_fips": [66], "county_fips": ["66010"]}),
                    _mk_legacy(2025, {"state_fips": [36], "county_fips": [short_cf]}),
                    _mk_legacy(2026, {}),
                ]
            )
        )
        assert str(ms_short.calculate("county_fips", 2026).values[0]) == "36061"

    ms_ny_tx_ny = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_legacy(2024, {"state_fips": [36], "county_fips": ["36061"]}),
                _mk_legacy(2025, {"state_fips": [48]}),
                _mk_legacy(2026, {"state_fips": [36]}),
            ]
        )
    )
    assert str(ms_ny_tx_ny.calculate("county_fips", 2026).values[0]) == "36001"

    s_gu = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35, 2026: 35}}},
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"spm": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "bedrooms": {2026: 2},
                    "state_code": {2025: "CA", 2026: "GU"},
                    "county_fips": {2026: "66010"},
                }
            },
        }
    )
    s_gu.set_input("state_code", 2026, "GU")
    assert s_gu.calculate("county_fips", 2026).tolist() == ["66010"]
    assert float(s_gu.calculate("hud_fair_market_rent", 2026)[0]) == 19_068.0

    ms_ca_gu = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_tx_legacy(
                    2025,
                    {
                        "block_geoid": ["060014001001009"],
                        "state_fips": [6],
                        "county_fips": ["06001"],
                    },
                ),
                _mk_tx_legacy(
                    2026,
                    {
                        "block_geoid": [""],
                        "state_fips": [66],
                        "county_fips": ["66010"],
                    },
                ),
            ]
        )
    )
    assert str(ms_ca_gu.calculate("block_geoid", 2026).values[0]) == ""
    assert int(ms_ca_gu.calculate("state_fips", 2026).values[0]) == 66
    assert str(ms_ca_gu.calculate("county_fips", 2026).values[0]) == "66010"
    assert float(ms_ca_gu.calculate("hud_fair_market_rent", 2026).values[0]) == 19_068.0

    # 6. Round-15: Dallas->Guam move without 2026 block_geoid column stops carrying Dallas block,
    #    and Manhattan->Guam->post-init NY does not resurrect 2024 Manhattan block
    def _mk_ha_ds(yr: int, **geo) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = True
        frames["household"] = frames["household"].assign(
            household_weight=1.0, bedrooms=2, tenant_pays_utilities=False, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [12_000.0],
                "pre_subsidy_rent": [24_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=yr, person=person, **frames)

    ms_dal_gu = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ha_ds(2025, state_fips=[48], block_geoid=["481130005021008"]),
                _mk_ha_ds(2026, state_fips=[66], county_fips=["66010"]),
            ]
        )
    )
    assert float(
        ms_dal_gu.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(15_468.0, abs=1.0)

    s_ny_gu_ny = Simulation(
        situation={
            "age": {2024: 35, 2025: 36, 2026: 37},
            "employment_income": {2026: 60_000},
            "block_geoid": {2024: "360610001001000"},
            "state_code": {2025: "GU"},
            "county_fips": {2025: "66010"},
        }
    )
    s_ny_gu_ny.set_input("state_code", 2026, "NY")
    assert float(s_ny_gu_ny.calculate("nyc_income_tax", 2026)[0]) == 0.0

    # 7. Round-16: direct CoreSimulation set_input, Guam aliases in dataset move,
    #    child-branch CA shadowing parent Guam, and prior in_nyc not overriding 2026 Albany block
    from policyengine_us.system import system as us_default_system

    sit_nyc = {
        "people": {"p": {"age": {"2026": 35}, "employment_income": {"2026": 60_000}}},
        "households": {
            "h": {"members": ["p"], "block_geoid": {"2026": "360610001001000"}}
        },
    }
    s_core_us = SimulationBuilder().build_from_dict(us_default_system, sit_nyc)
    s_core_us.calculate("nyc_income_tax", 2026)
    s_core_us.set_input("state_code", 2026, "CA")
    assert str(s_core_us.calculate("block_geoid", 2026)[0]).startswith("06")
    assert float(s_core_us.calculate("nyc_income_tax", 2026)[0]) == 0.0

    ms_gu_alias = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ha_ds(2025, state_fips=[48], block_geoid=["481130005021008"]),
                _mk_ha_ds(2026, state_code=["GU"], county=["GUAM_GU"]),
            ]
        )
    )
    assert float(
        ms_gu_alias.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(15_468.0, abs=1.0)

    parent_br = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ha_ds(2025, block_geoid=["360610001001000"]),
                _mk_ha_ds(2026, block_geoid=[""]),
            ]
        )
    )
    parent_br.set_input("county_fips", 2025, "66010")
    child_br = parent_br.get_branch("california")
    child_br.set_input("state_code", 2025, "CA")
    assert str(child_br.calculate("county_fips", 2026).values[0]) == "06001"
    assert float(child_br.calculate("hud_fair_market_rent", 2026).values[0]) == 34_944.0

    ms_sales = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ha_ds(2025, state_fips=[36], county_fips=["36061"], in_nyc=[True]),
                _mk_ha_ds(2026, block_geoid=["360010001001007"]),
            ]
        )
    )
    assert bool(ms_sales.calculate("in_nyc", 2026).values[0]) is False
    assert float(
        ms_sales.calculate("combined_sales_tax_rate", 2026).values[0]
    ) == pytest.approx(0.08, abs=1e-4)
    assert str(ms_sales.calculate("local_sales_tax_table", 2026).values[0]) == "B"


def test_us_round17_core_numeric_county_dataset_territory_alias_and_builder_reuse():
    from policyengine_core.errors import VariableNotFoundError
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    def _build(data, reuse=None):
        return SimulationBuilder().build_from_dict(system, data, simulation=reuse)

    # 1. Direct CoreSimulation numeric county_fips=66010 preserves Guam county & $15,468 HA
    renter = {
        "people": {
            "p": {
                "age": {2026: 35},
                "employment_income": {2026: 12_000},
                "pre_subsidy_rent": {2026: 24_000},
            }
        },
        "spm_units": {
            "u": {"members": ["p"], "receives_housing_assistance": {2026: True}}
        },
        "households": {
            "h": {
                "members": ["p"],
                "block_geoid": {2026: "481130005021008"},
                "bedrooms": {2026: 2},
                "tenant_pays_utilities": {2026: False},
            }
        },
    }
    for val in (66010, "66010"):
        sim = _build(renter)
        sim.set_input("county_fips", 2026, val)
        assert str(sim.calculate("county_fips", 2026)[0]) == "66010"
        assert float(sim.calculate("housing_assistance", 2026)[0]) == pytest.approx(
            15_468.0, abs=1.0
        )

    # 2. Dataset territory move via aliases (state_code="GU", county="GUAM_GU") keeps Guam in 2026 & 2027
    def _mk_ds(year, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({u + "_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = True
        frames["household"] = frames["household"].assign(
            household_weight=1.0, bedrooms=2, tenant_pays_utilities=False, **geo
        )
        person = pd.DataFrame(
            dict(
                person_id=[1],
                age=[35.0],
                employment_income=[12_000.0],
                pre_subsidy_rent=[24_000.0],
                **{"person_" + u + "_id": [1] for u in units},
            )
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    ms_gu = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds(2025, state_fips=[48], block_geoid=["481130005021008"]),
                _mk_ds(2026, state_code=["GU"], county=["GUAM_GU"]),
                _mk_ds(2027),
            ]
        )
    )
    for year in (2026, 2027):
        assert str(ms_gu.calculate("state_code_str", year).values[0]) == "GU"
        assert int(ms_gu.calculate("state_fips", year).values[0]) == 66
        assert str(ms_gu.calculate("county_fips", year).values[0]) == "66010"
        assert float(
            ms_gu.calculate("housing_assistance", year).values[0]
        ) == pytest.approx(15_468.0, abs=1.0)

    # 3. Builder reuse clears stale _inferred_geo_slots so explicit 2026 Manhattan survives 2025 edit
    data = {
        "age": {2025: 35, 2026: 36},
        "employment_income": {2026: 60_000},
        "block_geoid": {2025: "481130005021008", 2026: "360610001001000"},
    }
    sim_reused = _build(data, _build({"age": {2026: 99}}))
    sim_reused.set_input("state_code", 2025, "CA")
    assert str(sim_reused.calculate("block_geoid", 2026)[0]) == "360610001001000"
    assert float(sim_reused.calculate("nyc_income_tax", 2026)[0]) == pytest.approx(
        1_715.49, abs=1.0
    )

    # 4. Failed builder reuse restores _us_geo_post_init_ready so later edits still sync
    sim_fail = _build(
        {
            "age": {2026: 35},
            "employment_income": {2026: 50_000},
            "block_geoid": {2026: "360610001001000"},
        }
    )
    assert float(sim_fail.calculate("nyc_income_tax", 2026)[0]) > 1_000.0
    with pytest.raises(VariableNotFoundError):
        _build({"not_a_real_variable": {2026: 1}}, sim_fail)
    sim_fail.set_input("state_code", 2026, "CA")
    assert str(sim_fail.calculate("block_geoid", 2026)[0]).startswith("06")
    assert float(sim_fail.calculate("nyc_income_tax", 2026)[0]) == 0.0


def test_us_round18_dataset_county_str_guam_ny_cd_int_branch_spm_and_rejected_reuse():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system
    from spm_calculator.errors import SPMInputError

    def _mk_ds(year, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({u + "_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = True
        frames["household"] = frames["household"].assign(
            household_weight=1.0, bedrooms=2, tenant_pays_utilities=False, **geo
        )
        person = pd.DataFrame(
            dict(
                person_id=[1],
                age=[35.0],
                employment_income=[12_000.0],
                pre_subsidy_rent=[24_000.0],
                **{"person_" + u + "_id": [1] for u in units},
            )
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1a. Dallas -> Guam via county_str="GUAM_GU" moves both 2026 & 2027 to Guam ($15,468)
    ms_gu = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds(2025, state_fips=[48], block_geoid=["481130005021008"]),
                _mk_ds(2026, county_str=["GUAM_GU"]),
                _mk_ds(2027),
            ]
        )
    )
    for y in (2026, 2027):
        assert str(ms_gu.calculate("state_code_str", y).values[0]) == "GU"
        assert int(ms_gu.calculate("state_fips", y).values[0]) == 66
        assert str(ms_gu.calculate("county_fips", y).values[0]) == "66010"
        assert float(
            ms_gu.calculate("housing_assistance", y).values[0]
        ) == pytest.approx(15_468.0, abs=1.0)

    # 1b. Guam -> Manhattan via state_code="NY", county="NEW_YORK_COUNTY_NY" keeps NY through 2027
    ms_ny = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds(2025, state_fips=[66], county_fips=["66010"], block_geoid=[""]),
                _mk_ds(2026, state_code=["NY"], county=["NEW_YORK_COUNTY_NY"]),
                _mk_ds(2027),
            ]
        )
    )
    for y in (2026, 2027):
        assert str(ms_ny.calculate("state_code_str", y).values[0]) == "NY"
        assert int(ms_ny.calculate("state_fips", y).values[0]) == 36
        assert str(ms_ny.calculate("county_fips", y).values[0]) == "36061"
        assert float(
            ms_ny.calculate("housing_assistance", y).values[0]
        ) == pytest.approx(20_400.0, abs=1.0)

    # 2. Mixed block coverage with integer congressional_district_geoid
    units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
    ids = [1, 2]
    frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
    frames["household"] = frames["household"].assign(
        household_weight=1.0,
        state_fips=[48, 6],
        block_geoid=["481130005021008", ""],
        congressional_district_geoid=[4801, 603],
    )
    people = pd.DataFrame(
        {"person_id": ids, "age": [35, 36], **{f"person_{u}_id": ids for u in units}}
    )
    ms_cd = Microsimulation(
        dataset=USSingleYearDataset(time_period=2026, person=people, **frames)
    )
    assert ms_cd.calculate("congressional_district_geoid", 2026).tolist() == [4830, 603]

    # 3. Core child branch SPM receipts are isolated from parent in both directions
    data = {
        "age": {2024: [35, 35], 2025: [36, 36]},
        "state_code": {2024: ["NY", "TX"], 2025: ["NY", "TX"]},
        "county_fips": {2024: [36061, "48113"], 2025: ["36061", "48113"]},
    }
    parent = SimulationBuilder().build_from_dict(system, data)
    child = parent.get_branch("child")
    child.set_input("county_fips", 2025, [36061, "48113"])
    parent_2025 = parent.calculate("spm_unit_spm_threshold", 2025)
    assert float(parent_2025[0]) == pytest.approx(22_090.94, abs=5.0)
    with pytest.raises(SPMInputError):
        child.calculate("spm_unit_spm_threshold", 2025)
    child2 = parent.get_branch("child2")
    child2.set_input("county_fips", 2024, ["36061", "48113"])
    assert len(child2.calculate("spm_unit_spm_threshold", 2024)) == 2
    with pytest.raises(SPMInputError):
        parent.calculate("spm_unit_spm_threshold", 2024)

    # 4. Rejected flat builder reuse does not mutate the existing simulation
    sim = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2026: 35},
            "employment_income": {2026: 60_000},
            "block_geoid": {2026: "360610001001000"},
        },
    )
    sim.calculate("nyc_income_tax", 2026)
    with pytest.raises(GeographyConflictError):
        SimulationBuilder().build_from_dict(
            system,
            {
                "age": {2026: 35},
                "block_geoid": {2026: "481130005021008"},
                "state_code": {2026: "CA"},
            },
            simulation=sim,
        )
    assert str(sim.calculate("block_geoid", 2026)[0]) == "360610001001000"
    assert str(sim.calculate("state_code_str", 2026)[0]) == "NY"


def test_us_round19_rejected_rebuild_restore_sales_tax_carry_and_state_only_tx_county():
    """Round-19 regressions:
    1. Core-rejected flat & nested rebuilds atomically restore existing geography & tax results.
    2. Prior-year in_nyc=True does not override explicit 2026 Westchester county/place for sales tax.
    3. State-only move to Texas derives a valid TX county_fips (not blank).
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    # 1. Core-rejected flat rebuild (invalid enum None) preserves Manhattan location and NYC tax
    sim = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2026: 35},
            "employment_income": {2026: 60_000},
            "block_geoid": {2026: "360610001001000"},
        },
    )
    nyc_before = float(sim.calculate("nyc_income_tax", 2026)[0])
    assert nyc_before > 0
    with pytest.raises(ValueError):
        SimulationBuilder().build_from_dict(
            system, {"state_code": {2026: [None]}}, simulation=sim
        )
    assert str(sim.calculate("state_code_str", 2026)[0]) == "NY"
    assert str(sim.calculate("block_geoid", 2026)[0]) == "360610001001000"
    assert float(sim.calculate("nyc_income_tax", 2026)[0]) == pytest.approx(nyc_before)

    # 2. Prior-year in_nyc=True does not override 2026 Mount Vernon (36119 + place 49121)
    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=1.0, **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    ms_flag = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _year(
                    2026, state_fips=[36], county_fips=["36119"], place_fips=["49121"]
                ),
            ]
        )
    )
    assert bool(ms_flag.calculate("in_nyc", 2026).iloc[0]) is False
    assert float(
        ms_flag.calculate("combined_sales_tax_rate", 2026).iloc[0]
    ) == pytest.approx(0.08375)
    assert str(ms_flag.calculate("local_sales_tax_table", 2026).iloc[0]) == "B"

    # 3. State-only move NY -> TX resolves a valid TX county_fips (48001)
    sim_tx = Simulation(
        situation={
            "people": {"p": {"age": {2025: 35, 2026: 36}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_name": {2025: "NY", 2026: "TX"},
                    "zip_code": {2025: "10001"},
                }
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
        }
    )
    assert int(sim_tx.calculate("state_fips", 2026)[0]) == 48
    assert str(sim_tx.calculate("county_fips", 2026)[0]) == "48001"


def test_us_round20_transactional_rebuild_sales_tax_county_place_blank_fmr_and_guam_none():
    """Round-20 regressions:
    1. Rejected 2-row rebuild leaves 1-row Manhattan wages, block, and taxes intact.
    2. Successful Manhattan -> Dallas rebuild clears stale state/NYC tax caches.
    3. 2025 Manhattan -> 2026 county=WESTCHESTER_COUNTY_NY or place_fips=49121 updates county/sales tax.
    4. GU -> TX with blank '' or None county_fips cell derives 48001 and non-zero HUD FMR.
    5. GU + NY set_input('zip_code', 2026, [None, '10001']) preserves GU (zero state tax).
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    # 1 & 2. Transactional rebuild (rejected 2-row + successful Manhattan -> Dallas)
    s1 = SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2026: 35},
            "employment_income": {2026: 60_000},
            "block_geoid": {2026: "360610001001000"},
        },
    )
    st_ny = float(s1.calculate("state_income_tax", 2026)[0])
    nyc_ny = float(s1.calculate("nyc_income_tax", 2026)[0])
    assert st_ny > 0 and nyc_ny > 0
    with pytest.raises(ValueError):
        SimulationBuilder().build_from_dict(
            system,
            {
                "employment_income": {2026: [90_000, 80_000]},
                "state_code": {2026: [None, None]},
            },
            simulation=s1,
        )
    assert s1.calculate("block_geoid", 2026).tolist() == ["360610001001000"]
    assert s1.calculate("employment_income", 2026).tolist() == [60_000.0]
    assert float(s1.calculate("nyc_income_tax", 2026)[0]) == pytest.approx(nyc_ny)

    SimulationBuilder().build_from_dict(
        system,
        {
            "age": {2026: 35},
            "employment_income": {2026: 60_000},
            "block_geoid": {2026: "481130005021008"},
        },
        simulation=s1,
    )
    assert s1.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(s1.calculate("state_income_tax", 2026)[0]) == 0.0
    assert float(s1.calculate("nyc_income_tax", 2026)[0]) == 0.0

    # 3 & 4. Dataset county/place transitions & blank county_fips FMR
    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=1.0, **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    s_west = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _year(2026, state_fips=[36], county=["WESTCHESTER_COUNTY_NY"]),
            ]
        )
    )
    assert s_west.calculate("county_fips", 2026).tolist() == ["36119"]
    assert s_west.calculate("in_nyc", 2026).tolist() == [False]
    assert s_west.calculate("local_sales_tax_table", 2026).tolist() == ["B"]
    assert float(s_west.calculate("combined_sales_tax_rate", 2026).iloc[0]) < 0.088

    s_mv = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _year(2026, state_fips=[36], place_fips=["49121"]),
            ]
        )
    )
    assert s_mv.calculate("county_fips", 2026).tolist() == ["36119"]
    assert s_mv.calculate("in_nyc", 2026).tolist() == [False]
    assert float(
        s_mv.calculate("combined_sales_tax_rate", 2026).iloc[0]
    ) == pytest.approx(0.08375)
    assert s_mv.calculate("local_sales_tax_table", 2026).tolist() == ["B"]

    for cf_val in ("", None):
        s_tx = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _year(2025, state_fips=[66], county_fips=["66010"]),
                    _year(2026, state_fips=[48], county_fips=[cf_val]),
                ]
            )
        )
        assert s_tx.calculate("county_fips", 2026).tolist() == ["48001"]
        assert float(s_tx.calculate("hud_fair_market_rent", 2026).iloc[0]) > 5000.0

    # 5. GU + NY partial ZIP edit preserves GU
    s_gu = Simulation(
        situation={
            "people": {
                "p0": {"age": {2026: 35}, "employment_income": {2026: 60_000}},
                "p1": {"age": {2026: 35}, "employment_income": {2026: 60_000}},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {2026: "GU"}},
                "h1": {"members": ["p1"], "state_code": {2026: "NY"}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        }
    )
    s_gu.set_input("zip_code", 2026, [None, "10001"])
    assert s_gu.calculate("state_code_str", 2026).tolist() == ["GU", "NY"]
    assert float(s_gu.calculate("state_income_tax", 2026)[0]) == 0.0


def test_us_round21_blank_county_with_place_partial_none_edits_and_reformed_baseline():
    """Round-21 regressions:
    1. 2025 Manhattan -> 2026 place_fips=49121 + blank/None county_fips derives 36119 & non-zero FMR.
    2. Partial state_fips / block_geoid [None, ...] edits preserve untouched rows and inferred provenance.
    3. Rebuilding a reformed Manhattan simulation to Dallas refreshes both reform and baseline.
    """
    import pandas as pd
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=1.0, **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. Blank/None county_fips cell alongside place_fips=49121 still writes 36119
    for cf_val in ("", None):
        ms = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _year(
                        2025,
                        state_fips=[36],
                        county_fips=["36061"],
                        place_fips=["51000"],
                        in_nyc=[True],
                    ),
                    _year(
                        2026,
                        state_fips=[36],
                        county_fips=[cf_val],
                        place_fips=["49121"],
                    ),
                ]
            )
        )
        assert ms.calculate("county_fips", 2026).tolist() == ["36119"]
        assert float(ms.calculate("hud_fair_market_rent", 2026).iloc[0]) > 20_000.0

    # 2. Partial state_fips and block_geoid None edits preserve untouched rows
    s_gu = Simulation(
        situation={
            "people": {
                "p0": {"age": {2026: 35}, "employment_income": {2026: 60_000}},
                "p1": {"age": {2026: 35}, "employment_income": {2026: 60_000}},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {2026: "GU"}},
                "h1": {"members": ["p1"], "state_code": {2026: "NY"}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        }
    )
    s_gu.set_input("state_fips", 2026, [None, 36])
    assert s_gu.calculate("state_code_str", 2026).tolist() == ["GU", "NY"]
    assert float(s_gu.calculate("state_income_tax", 2026)[0]) == 0.0

    s_bg = Simulation(
        situation={
            "people": {"p0": {"age": {2026: 35}}, "p1": {"age": {2026: 35}}},
            "households": {
                "h0": {"members": ["p0"], "block_geoid": {2026: "360610001001000"}},
                "h1": {"members": ["p1"], "state_code": {2026: "CA"}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        }
    )
    s_bg.set_input("block_geoid", 2026, [None, "481130005021008"])
    assert s_bg.calculate("block_geoid", 2026).tolist() == [
        "360610001001000",
        "481130005021008",
    ]

    # 3. Rebuilding a reformed simulation refreshes baseline as well as reform
    reform = Reform.from_dict(
        {"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01.2100-12-31": 2400}},
        country_id="us",
    )
    s_ref = Simulation(
        reform=reform,
        situation={
            "people": {"p": {"age": {2026: 35}, "employment_income": {2026: 60_000}}},
            "households": {
                "h": {"members": ["p"], "block_geoid": {2026: "360610001001000"}}
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
        },
    )
    assert float(s_ref.calculate("state_income_tax", 2026)[0]) > 0
    assert float(s_ref.baseline.calculate("state_income_tax", 2026)[0]) > 0
    SimulationBuilder().build_from_dict(
        s_ref.tax_benefit_system,
        {
            "age": {2026: 35},
            "employment_income": {2026: 60_000},
            "block_geoid": {2026: "481130005021008"},
        },
        simulation=s_ref,
    )
    assert float(s_ref.calculate("state_income_tax", 2026)[0]) == 0.0
    assert float(s_ref.baseline.calculate("state_income_tax", 2026)[0]) == 0.0


def test_us_round22_missing_county_sentinels_numeric_partial_edit_and_legacy_nyc_place():
    """Round-22 regressions:
    1. nan, pd.NA, and '00000' county_fips cells with place_fips='49121' derive '36119' & FMR.
    2. Numeric partial set_input('county_fips', 2026, [None, 48113]) preserves row 0 county_fips & FMR.
    3. Legacy place_fips='3651000' and '00000' in New York County still compute NYC income tax.
    """
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=1.0, **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. nan, pd.NA, '00000' county_fips cells derive Westchester 36119
    for cf_val in (float("nan"), pd.NA, "00000"):
        ms = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _year(
                        2025,
                        state_fips=[36],
                        county_fips=["36061"],
                        place_fips=["51000"],
                        in_nyc=[True],
                    ),
                    _year(
                        2026,
                        state_fips=[36],
                        county_fips=[cf_val],
                        place_fips=["49121"],
                    ),
                ]
            )
        )
        assert ms.calculate("county_fips", 2026).tolist() == ["36119"]
        assert float(
            ms.calculate("hud_fair_market_rent", 2026).iloc[0]
        ) == pytest.approx(30_348.0, abs=10.0)

    # 2. Numeric partial edit [None, 48113] preserves row 0's 36061 and FMR
    s2 = Simulation(
        situation={
            "people": {"p0": {"age": {2026: 35}}, "p1": {"age": {2026: 35}}},
            "households": {
                "h0": {"members": ["p0"], "county_fips": {2026: "36061"}},
                "h1": {"members": ["p1"], "county_fips": {2026: "06037"}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        }
    )
    s2.set_input("county_fips", 2026, [None, 48113])
    assert str(s2.calculate("county_fips", 2026)[0]) == "36061"
    assert float(s2.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
        30_348.0, abs=10.0
    )

    # 3. Legacy 7-digit '3651000' and sentinel '00000' compute NYC income tax
    for pf in ("51000", "", "3651000", "00000"):
        ms3 = Microsimulation(
            dataset=_year(2026, state_fips=[36], county_fips=["36061"], place_fips=[pf])
        )
        assert float(ms3.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
            1715.49, abs=1.0
        )


def test_us_round23_core_partial_county_interstate_move_and_county_str():
    """Round-23 regressions:
    1. Core SimulationBuilder partial county edit [None, 48113] preserves row 0 Manhattan FMR.
    2. Carried 2025 block does not overwrite an explicit 2026 NY -> TX interstate move.
    3. Legacy single-year dataset with county_str='NEW_YORK_COUNTY_NY' preserves 36061 & NYC tax.
    """
    import pandas as pd
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    # 1. Core SimulationBuilder direct path partial county edit
    sit = {
        "people": {"p0": {"age": {2026: 35}}, "p1": {"age": {2026: 35}}},
        "households": {
            "h0": {"members": ["p0"], "county_fips": {2026: "36061"}},
            "h1": {"members": ["p1"], "county_fips": {2026: "06037"}},
        },
        "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
        "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
        "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
        "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
    }
    core_sim = SimulationBuilder().build_from_dict(system, sit)
    core_sim.set_input("county_fips", 2026, [None, 48113])
    assert str(core_sim.calculate("county_fips", 2026)[0]) == "36061"
    assert float(core_sim.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
        30_348.0, abs=10.0
    )

    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=1.0, **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 2. Carried 2025 block must not overwrite explicit 2026 NY -> TX interstate move
    ms_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    block_geoid=["360610001001000"],
                    state_fips=[36],
                    county_fips=["36061"],
                ),
                _year(2026, block_geoid=[""], state_fips=[48], county_fips=["48113"]),
            ]
        )
    )
    assert ms_move.calculate("state_code", 2026).tolist() == ["TX"]
    assert ms_move.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms_move.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms_move.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 3. Single-year legacy dataset with county_str='NEW_YORK_COUNTY_NY'
    ms_cs = Microsimulation(
        dataset=_year(2026, state_fips=[36], county_str=["NEW_YORK_COUNTY_NY"])
    )
    assert ms_cs.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(ms_cs.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1715.49, abs=1.0
    )


def test_us_round24_move_stop_cold_county_str_blank_carry_state_alias_and_mixed_cf():
    """Round-24 regressions:
    1. Editing 2025 county_fips does not overwrite an explicit 2026 interstate move.
    2. Cold-cache partial county_fips edit preserves untouched legacy county_str row.
    3. Blank 2026 county_str='' still carries 2025 county_str when state is unchanged.
    4. Single-year legacy dataset with state_code/state_name/state_code_str='NY' matches state_fips=36.
    5. Mixed future-year county_fips=['', '06037'] patches blank row 0 after 2025 edit without touching row 1.
    """
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y, n=1, **geo):
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0] * n, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. Editing 2025 does not overwrite explicit 2026 Dallas destination
    ms_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    block_geoid=["360610001001000"],
                    state_fips=[36],
                    county_fips=["36061"],
                ),
                _year(2026, block_geoid=[""], state_fips=[48], county_fips=["48113"]),
            ]
        )
    )
    ms_move.set_input("county_fips", 2025, ["06037"])
    assert ms_move.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms_move.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 2. Cold-cache partial edit preserves untouched county_str='NEW_YORK_COUNTY_NY'
    ms_cold = Microsimulation(
        dataset=_year(
            2026,
            n=2,
            state_fips=[36, 6],
            county_str=["NEW_YORK_COUNTY_NY", "LOS_ANGELES_COUNTY_CA"],
        )
    )
    ms_cold.set_input("county_fips", 2026, [None, 48113])
    assert [str(v) for v in ms_cold.calculate("county_fips", 2026).tolist()] == [
        "36061",
        "48113",
    ]
    assert float(ms_cold.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1715.49, abs=1.0
    )

    # 3. Blank 2026 county_str='' carries 2025 county_str in same state
    ms_blank_cs = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[36], county_str=["NEW_YORK_COUNTY_NY"]),
                _year(2026, state_fips=[36], county_str=[""]),
            ]
        )
    )
    assert ms_blank_cs.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(
        ms_blank_cs.calculate("nyc_income_tax", 2026).iloc[0]
    ) == pytest.approx(1715.49, abs=1.0)

    # 4. State aliases on single-year legacy dataset match state_fips=36 FMR ($20,424)
    ref_fmr = float(
        Simulation(dataset=_year(2026, state_fips=[36], bedrooms=[2])).calculate(
            "hud_fair_market_rent", 2026
        )[0]
    )
    for alias in ("state_code", "state_name", "state_code_str"):
        s_al = Simulation(dataset=_year(2026, bedrooms=[2], **{alias: ["NY"]}))
        assert s_al.calculate("county_fips", 2026).tolist() == ["36001"]
        assert float(s_al.calculate("hud_fair_market_rent", 2026)[0]) == pytest.approx(
            ref_fmr, abs=1.0
        )

    # 5. Mixed future-year county_fips=['', '06037'] patches row 0 after 2025 edit
    ms_mix = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    n=2,
                    state_fips=[36, 6],
                    county_fips=["", "06037"],
                    bedrooms=[2, 2],
                ),
                _year(
                    2026,
                    n=2,
                    state_fips=[36, 6],
                    county_fips=["", "06037"],
                    bedrooms=[2, 2],
                ),
            ]
        )
    )
    ms_mix.set_input("county_fips", 2025, ["36047", None])
    assert ms_mix.calculate("county_fips", 2026).tolist() == ["36047", "06037"]
    assert float(
        ms_mix.calculate("hud_fair_market_rent", 2026).iloc[0]
    ) == pytest.approx(34_920.0, abs=10.0)


def test_us_round25_state_guarded_cold_edit_current_county_str_barrier_and_safmr():
    """Round-25 regressions:
    1. Cold-cache partial county edit does not pull 2025 Manhattan across a 2026 NY->TX move.
    2. Explicit 2026 county_str='ALBANY_COUNTY_NY' beats 2025 county='NEW_YORK_COUNTY_NY',
       and NY->TX(no county)->NY blocks 2025 Manhattan from resurrecting in 2027.
    3. Editing 2025 county_fips='36047' does not leak Brooklyn's block/NYC place past a
       2026 TX move into 2027 NY ($0 NYC tax).
    4. Non-ZCTA HUD SAFMR ZIP 66036 (KS) preserves zip_code='66036' and returns $15,120/yr.
    """
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y, n=1, **geo):
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0] * n, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. Partial edit at 2026 preserves untouched Texas row 0 ($0 state & NYC tax)
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    n=2,
                    state_fips=[36, 6],
                    county_str=["NEW_YORK_COUNTY_NY", "LOS_ANGELES_COUNTY_CA"],
                ),
                _year(
                    2026,
                    n=2,
                    state_fips=[48, 6],
                    county_str=["", "LOS_ANGELES_COUNTY_CA"],
                ),
            ]
        )
    )
    ms1.set_input("county_fips", 2026, [None, 48113])
    assert float(ms1.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms1.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 2a. Explicit 2026 county_str='ALBANY_COUNTY_NY' beats 2025 county='NEW_YORK_COUNTY_NY'
    ms2a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[36], county=["NEW_YORK_COUNTY_NY"]),
                _year(2026, state_fips=[36], county_str=["ALBANY_COUNTY_NY"]),
            ]
        )
    )
    assert ms2a.calculate("county_fips", 2026).tolist() == ["36001"]
    assert float(ms2a.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 2b. NY -> TX (no county) -> NY does not resurrect 2025 Manhattan in 2027
    ms2b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[36], county=["NEW_YORK_COUNTY_NY"]),
                _year(2026, state_fips=[48]),
                _year(2027, state_fips=[36]),
            ]
        )
    )
    assert ms2b.calculate("county_fips", 2027).tolist() == ["36001"]
    assert float(ms2b.calculate("nyc_income_tax", 2027).iloc[0]) == pytest.approx(0.0)

    # 3. 2025 edit '36047' does not leak Brooklyn block/place past 2026 TX move into 2027 NY
    ms3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[36], county_fips=[""]),
                _year(2026, state_fips=[48], county_fips=["48113"]),
                _year(2027, state_fips=[36], county_fips=[""]),
            ]
        )
    )
    ms3.set_input("county_fips", 2025, "36047")
    assert ms3.calculate("county_fips", 2027).tolist() == ["36001"]
    assert float(ms3.calculate("nyc_income_tax", 2027).iloc[0]) == pytest.approx(0.0)

    # 4. Non-ZCTA HUD SAFMR ZIP 66036 (KS) preserves zip_code='66036' and returns $15,120/yr
    s4 = Simulation(
        situation={
            "people": {"p": {"age": {2026: 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {2026: "KS"},
                    "zip_code": {2026: "66036"},
                    "bedrooms": {2026: 2},
                }
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
        }
    )
    assert str(s4.calculate("zip_code", 2026)[0]) == "66036"
    assert float(s4.calculate("small_area_fair_market_rent", 2026)[0]) == pytest.approx(
        15_120.0, abs=1.0
    )


def test_us_round26_same_state_preserves_zip_county_only_move_barrier_and_county_precedence():
    """Round-26 regressions:
    1. Same-state set_input('state_code', 2026, 'KS') preserves non-ZCTA ZIP 66036 ($15,120 SAFMR).
    2. County-only dataset (2025 36061 -> 2026 48113, no state/block cols) + 2025 set_input('36047')
       writes a block barrier at 2026 so Dallas pays $0 NY & $0 NYC tax.
    3. Legacy dataset with 2025 county='MARION_COUNTY_IN' and 2026 county_fips='18003' uses Allen County
       ($938.10 county tax, not Marion $1,191.80), and NY -> IN move does not raise ParameterNotFoundError.
    """
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    # 1. Same-state edit preserves non-ZCTA postal ZIP 66036
    s1 = Simulation(
        situation={
            "people": {"p": {"age": {2026: 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {2026: "KS"},
                    "zip_code": {2026: "66036"},
                    "bedrooms": {2026: 2},
                }
            },
            "tax_units": {"t": {"members": ["p"]}},
            "families": {"f": {"members": ["p"]}},
            "spm_units": {"s": {"members": ["p"]}},
            "marital_units": {"m": {"members": ["p"]}},
        }
    )
    s1.set_input("state_code", 2026, "KS")
    assert str(s1.calculate("zip_code", 2026)[0]) == "66036"
    assert float(s1.calculate("small_area_fair_market_rent", 2026)[0]) == pytest.approx(
        15_120.0, abs=1.0
    )

    def _year(y, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 2. County-only panel (no state/block cols): 2025 edit '36047' stops at 2026 Dallas '48113'
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, county_fips=["36061"]),
                _year(2026, county_fips=["48113"]),
            ]
        )
    )
    ms2.set_input("county_fips", 2025, "36047")
    assert ms2.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms2.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms2.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 3a. 2026 county_fips='18003' beats 2025 county='MARION_COUNTY_IN'
    ms3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[18], county=["MARION_COUNTY_IN"]),
                _year(2026, state_fips=[18], county_fips=["18003"]),
            ]
        )
    )
    assert ms3.calculate("county_str", 2026).tolist() == ["ALLEN_COUNTY_IN"]
    assert float(ms3.calculate("in_county_tax", 2026).iloc[0]) == pytest.approx(
        938.10, abs=1.0
    )

    # 3b. NY -> IN move does not retain Manhattan county enum in Indiana
    ms3b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[36], county=["NEW_YORK_COUNTY_NY"]),
                _year(2026, state_fips=[18]),
            ]
        )
    )
    assert ms3b.calculate("county_str", 2026).tolist() == ["ADAMS_COUNTY_IN"]
    assert float(ms3b.calculate("in_county_tax", 2026).iloc[0]) > 0.0


def test_us_round27_regressions():
    """Round 27 regression suite covering all 7 US + territory ZIP findings."""
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
        County,
    )
    from policyengine_us.variables.household.demographic.geographic.state_code import (
        StateCode,
    )
    from policyengine_us.variables.household.demographic.geographic.state_name import (
        StateName,
    )

    units = ("household", "family", "tax_unit", "spm_unit", "marital_unit")

    def _year(y: int, **hh_cols):
        frames = {
            u: pd.DataFrame({f"{u}_id": [1], **(hh_cols if u == "household" else {})})
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1a. Editing 2025 twice (36061 -> 36047 -> 36061) never erases 2026 Dallas move
    ms1a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, county_fips=["36061"]),
                _year(2026, county_fips=["48113"]),
            ]
        )
    )
    ms1a.set_input("county_fips", 2025, "36047")
    assert ms1a.calculate("county_fips", 2026).tolist() == ["48113"]
    ms1a.set_input("county_fips", 2025, "36061")
    assert ms1a.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms1a.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms1a.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 1b. Warming county_fips cache for 2026 (no 2026 geo) does not invent a barrier
    ms1b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, county_fips=["36061"]),
                _year(2026),
            ]
        )
    )
    assert ms1b.calculate("county_fips", 2026).tolist() == ["36061"]
    ms1b.set_input("county_fips", 2025, "36047")
    assert ms1b.calculate("county_fips", 2026).tolist() == ["36047"]
    assert int(ms1b.calculate("state_fips", 2026).iloc[0]) == 36

    # 2. Same-state edit on unanchored Marion County 18097 dataset keeps Marion County
    ms2 = Microsimulation(dataset=_year(2026, county_fips=["18097"]))
    tax_before = float(ms2.calculate("in_county_tax", 2026).iloc[0])
    ms2.set_input("state_code", 2026, "IN")
    assert ms2.calculate("county_fips", 2026).tolist() == ["18097"]
    assert float(ms2.calculate("in_county_tax", 2026).iloc[0]) == pytest.approx(
        tax_before
    )

    # 3. County-only USMultiYearDataset (NY 2025 -> Dallas TX 2026) sets state_fips=48
    ms3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, county=[County.NEW_YORK_COUNTY_NY.index]),
                _year(2026, county=[County.DALLAS_COUNTY_TX.index]),
            ]
        )
    )
    assert int(ms3.calculate("state_fips", 2026).iloc[0]) == 48
    assert ms3.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms3.calculate("ca_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    ms3.set_input("county", 2025, "KINGS_COUNTY_NY")
    assert int(ms3.calculate("state_fips", 2026).iloc[0]) == 48
    assert ms3.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms3.calculate("ca_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 4. StateCode.TX.index == 42 resolves TX (48), NOT PA (42)
    sim4 = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2026": StateCode.TX.index}}
            },
        }
    )
    assert int(sim4.calculate("state_fips", 2026)[0]) == 48
    sim4.set_input("state_code", 2026, StateCode.NY.index)
    assert int(sim4.calculate("state_fips", 2026)[0]) == 36
    sim4.set_input("state_code", 2026, 42)
    assert int(sim4.calculate("state_fips", 2026)[0]) == 48
    sim4b = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {"members": ["p"], "state_name": {"2026": StateName.TX.index}}
            },
        }
    )
    assert int(sim4b.calculate("state_fips", 2026)[0]) == 48

    # 5. Same-state edit does not resurrect older postal ZIP 66036 onto 2026 66002
    sim5 = Simulation(
        situation={
            "people": {"p": {"age": {"2025": 35, "2026": 36}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2025": "66036", "2026": "66002"},
                    "bedrooms": {"2025": 2, "2026": 2},
                }
            },
        }
    )
    fmr_before = float(sim5.calculate("small_area_fair_market_rent", 2026)[0])
    sim5.set_input("state_code", 2026, "KS")
    assert sim5.calculate("zip_code", 2026)[0] == "66002"
    assert float(
        sim5.calculate("small_area_fair_market_rent", 2026)[0]
    ) == pytest.approx(fmr_before)

    # 6a. Dataset loading preserves compatible postal ZIP 66036 alongside block
    ms6a = Microsimulation(
        dataset=_year(
            2026,
            block_geoid=["200019526001001"],
            zip_code=["66036"],
            bedrooms=[2],
        )
    )
    assert ms6a.calculate("zip_code", 2026).tolist() == ["66036"]
    assert float(
        ms6a.calculate("small_area_fair_market_rent", 2026).iloc[0]
    ) == pytest.approx(15_120.0)

    # 6b. Two-household situation future propagation keeps KS postal ZIP 66036
    sim6b = Simulation(
        situation={
            "people": {
                "p1": {"age": {"2025": 35, "2026": 36}},
                "p2": {"age": {"2025": 35, "2026": 36}},
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "zip_code": {"2025": "66036"},
                    "bedrooms": {"2025": 2, "2026": 2},
                },
                "h2": {
                    "members": ["p2"],
                    "zip_code": {"2025": "10001", "2026": "10001"},
                    "bedrooms": {"2025": 2, "2026": 2},
                },
            },
        }
    )
    sim6b.set_input("state_code", 2025, ["KS", None])
    assert sim6b.calculate("zip_code", 2026).tolist() == ["66036", "10001"]

    # 7. Guam with valid Hagatna ZIP 96910 calculates cleanly
    sim7 = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2026": "GU"},
                    "zip_code": {"2026": "96910"},
                }
            },
        }
    )
    assert sim7.calculate("state_code", 2026).decode_to_str()[0] == "GU"
    assert sim7.calculate("zip_code", 2026)[0] == "96910"
    assert sim7.calculate("three_digit_zip_code", 2026)[0] == "969"


def test_us_round28_regressions():
    """Round 28 regression suite covering US1-US5."""
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    units = ("household", "family", "tax_unit", "spm_unit", "marital_unit")

    def _year2(y: int, weights=None, **hh_cols):
        n = len(next(iter(hh_cols.values()))) if hh_cols else 2
        ids = list(range(1, n + 1))
        hh_df = pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": weights if weights is not None else [1.0] * n,
                **hh_cols,
            }
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # US1: Mixed block column in 2026 does not let 2025 edit overwrite 2026 Dallas move
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year2(2025, county_fips=["36061", "36061"]),
                _year2(
                    2026,
                    county_fips=["48113", "48113"],
                    block_geoid=["", "481130001001001"],
                ),
            ]
        )
    )
    ms1.set_input("county_fips", 2025, ["36047", None])
    assert ms1.calculate("county_fips", 2026).tolist() == ["48113", "48113"]
    assert float(ms1.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms1.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # US2: Subsampling preserves recorded move barriers so retained HH stays in Dallas
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year2(2025, weights=[0.0, 1.0], county_fips=["36061", "36061"]),
                _year2(2026, weights=[0.0, 1.0], county_fips=["36061", "48113"]),
            ]
        )
    )
    ms2.set_input("county_fips", 2025, ["36061", "36047"])
    ms2.subsample(1)
    assert ms2.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms2.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # US3: Unpadded 4-digit numeric county_fips (4013 -> 04013 Maricopa AZ) matches padded
    ms3 = Microsimulation(
        dataset=_year2(2026, county_fips=np.array([4013, "04013"], dtype=object))
    )
    assert ms3.calculate("state_fips", 2026).tolist() == [4, 4]
    az_taxes = ms3.calculate("az_income_tax", 2026).tolist()
    ca_taxes = ms3.calculate("ca_income_tax", 2026).tolist()
    assert az_taxes[0] == pytest.approx(az_taxes[1], abs=1e-4)
    assert ca_taxes == [pytest.approx(0.0), pytest.approx(0.0)]

    # US4: Legacy county_str display name ("New York County, NY") matches enum name
    ms4 = Microsimulation(
        dataset=_year2(2026, county_str=["New York County, NY", "NEW_YORK_COUNTY_NY"])
    )
    assert ms4.calculate("county_fips", 2026).tolist() == ["36061", "36061"]
    nyc_taxes = ms4.calculate("nyc_income_tax", 2026).tolist()
    assert nyc_taxes[0] > 1_000.0
    assert nyc_taxes[0] == pytest.approx(nyc_taxes[1], abs=1e-4)

    # US5a: Territory household preserves supplied zip_code & zip3 across same-territory edit
    sim5a = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2026": "GU"},
                    "zip_code": {"2026": "96910"},
                }
            },
        }
    )
    sim5a.set_input("state_code", 2026, "GU")
    assert sim5a.calculate("zip_code", 2026)[0] == "96910"
    assert sim5a.calculate("three_digit_zip_code", 2026)[0] == "969"

    # US5b: Guam three_digit_zip_code='969' survives alongside a CA household
    sim5b = Simulation(
        situation={
            "people": {
                "p1": {"age": {"2026": 35}},
                "p2": {"age": {"2026": 35}},
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "state_code": {"2026": "GU"},
                    "three_digit_zip_code": {"2026": "969"},
                },
                "h2": {
                    "members": ["p2"],
                    "zip_code": {"2026": "94601"},
                },
            },
        }
    )
    assert sim5b.calculate("three_digit_zip_code", 2026).tolist() == ["969", "946"]


def test_us_round29_regressions():
    import numpy as np
    import pandas as pd

    from policyengine_core.reforms import Reform
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _year2(y, weights=None, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids = list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": weights if weights is not None else [1.0] * n,
                **hh_cols,
            }
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # US-A: Geography axis with fixed UT + post-2020 multi-state non-ZCTA ZIP 84048 succeeds
    sim_ax = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2026": "UT"},
                    "zip_code": {"2026": "84048"},
                }
            },
            "axes": [[{"name": "state_fips", "min": 49, "max": 49, "count": 2}]],
        }
    )
    assert sim_ax.calculate("state_code", 2026).decode_to_str().tolist() == ["UT", "UT"]
    assert sim_ax.calculate("zip_code", 2026).tolist() == ["84048", "84048"]

    # US-B: Repeated 2025 edits (temporarily matching 2026, then changing back) preserve 2026 Dallas move
    ms_b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year2(2025, county_fips=["36061", "36061"]),
                _year2(
                    2026,
                    county_fips=["48113", "48113"],
                    block_geoid=["", "481130001001001"],
                ),
            ]
        )
    )
    ms_b.set_input("county_fips", 2025, ["48113", None])
    ms_b.set_input("county_fips", 2025, ["36061", None])
    assert ms_b.calculate("county_fips", 2026).tolist() == ["48113", "48113"]
    assert float(ms_b.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms_b.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # US-C: Subsampling a reform simulation rebuilds baseline with the remapped barrier index
    ctc_reform = Reform.from_dict(
        {"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01.2100-12-31": 2400}},
        country_id="us",
    )
    ms_c = Microsimulation(
        reform=ctc_reform,
        dataset=USMultiYearDataset(
            datasets=[
                _year2(2025, weights=[0.0, 1.0], county_fips=["36061", "36061"]),
                _year2(2026, weights=[0.0, 1.0], county_fips=["36061", "48113"]),
            ]
        ),
    )
    ms_c.set_input("county_fips", 2025, ["36061", "36047"])
    ms_c.subsample(1)
    assert ms_c.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms_c.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert ms_c.baseline.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(
        ms_c.baseline.calculate("ny_income_tax", 2026).iloc[0]
    ) == pytest.approx(0.0)
    assert float(
        ms_c.baseline.calculate("nyc_income_tax", 2026).iloc[0]
    ) == pytest.approx(0.0)

    # US-D: Reapplying AZ preserves unpadded 4-digit Maricopa County (4013 -> 04013)
    ms_d = Microsimulation(
        dataset=_year2(
            2026,
            county_fips=np.array([4013, "04013"], dtype=object),
            bedrooms=[1, 1],
        )
    )
    ms_d.set_input("state_code", 2026, ["AZ", "AZ"])
    assert ms_d.calculate("county_fips", 2026).tolist() == ["04013", "04013"]
    fmrs = ms_d.calculate("hud_fair_market_rent", 2026).tolist()
    assert fmrs[0] == pytest.approx(fmrs[1], abs=1e-4)
    assert fmrs[0] > 15_000.0

    # US-E: Compatible NY edit preserves legacy Mount Vernon place_fips (no Yonkers tax)
    ms_e = Microsimulation(
        dataset=_year2(
            2026,
            state_fips=[36],
            county_fips=["36119"],
            place_fips=["49121"],
        )
    )
    ms_e.set_input("state_code", 2026, ["NY"])
    assert ms_e.calculate("county_fips", 2026).tolist() == ["36119"]
    assert ms_e.calculate("place_fips", 2026).tolist() == ["49121"]
    assert bool(ms_e.calculate("in_yonkers", 2026).iloc[0]) is False
    assert float(
        ms_e.calculate("ny_yonkers_income_tax", 2026).iloc[0]
    ) == pytest.approx(0.0)

    # US-F: Non-ZCTA postal ZIP 66036 carries forward with its block into 2026
    sim_f = Simulation(
        situation={
            "people": {"p": {"age": {"2025": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2025": "66036"},
                    "bedrooms": {"2025": 2, "2026": 2},
                }
            },
        }
    )
    assert sim_f.calculate("zip_code", 2025)[0] == "66036"
    assert sim_f.calculate("zip_code", 2026)[0] == "66036"
    safmr_2026 = float(sim_f.calculate("small_area_fair_market_rent", 2026)[0])
    assert safmr_2026 == pytest.approx(15_120.0, abs=1.0)


def test_us_round30_regressions():
    import numpy as np
    import pandas as pd
    from spm_calculator.errors import SPMInputError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _year_ds(y, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids = list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # R30 #2: 2025 block-only Manhattan followed by explicit 2026 TX (48 / 48113) moves to Dallas
    ms_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year_ds(2025, block_geoid=["360610001001000"]),
                _year_ds(2026, state_fips=[48], county_fips=["48113"]),
            ]
        )
    )
    assert ms_move.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms_move.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms_move.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # R30 #3: ZIP edits preserve compatible state (NV + 89439 stays NV $0 tax; UT + 84048 succeeds)
    sim_nv = Simulation(
        situation={
            "people": {
                "p": {"age": {"2026": 35}, "employment_income": {"2026": 60_000}}
            },
            "households": {"h": {"members": ["p"], "state_code": {"2026": "NV"}}},
        }
    )
    sim_nv.set_input("zip_code", 2026, "89439")
    assert sim_nv.calculate("state_code", 2026).decode_to_str().tolist() == ["NV"]
    assert float(sim_nv.calculate("state_income_tax", 2026)[0]) == pytest.approx(0.0)

    sim_ut = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {"h": {"members": ["p"], "state_code": {"2026": "UT"}}},
        }
    )
    sim_ut.set_input("zip_code", 2026, "84048")
    assert sim_ut.calculate("state_code", 2026).decode_to_str().tolist() == ["UT"]
    assert sim_ut.calculate("zip_code", 2026).tolist() == ["84048"]

    # R30 #4: Reapplying the identical block preserves non-ZCTA postal ZIP 66036 & housing assistance
    sim_ha = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 12_000},
                    "pre_subsidy_rent": {"2026": 18_000},
                }
            },
            "spm_units": {
                "s": {"members": ["p"], "receives_housing_assistance": {"2026": True}}
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2026": "66036"},
                    "bedrooms": {"2026": 2},
                }
            },
        }
    )
    ha_before = float(sim_ha.calculate("housing_assistance", 2026)[0])
    blk = str(sim_ha.calculate("block_geoid", 2026)[0])
    sim_ha.set_input("block_geoid", 2026, blk)
    assert sim_ha.calculate("zip_code", 2026)[0] == "66036"
    assert float(sim_ha.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        ha_before, abs=0.01
    )

    # R30 #5: Reapplying AZ on numeric county_fips=4013 still preserves SPM_GEOGRAPHY_REQUIRED
    ms_spm = Microsimulation(
        dataset=_year_ds(2026, county_fips=np.array([4013, "04013"], dtype=object))
    )
    with pytest.raises(SPMInputError):
        ms_spm.calculate("spm_unit_spm_threshold", 2026)
    ms_spm.set_input("state_code", 2026, ["AZ", "AZ"])
    assert ms_spm.calculate("county_fips", 2026).tolist() == ["04013", "04013"]
    with pytest.raises(SPMInputError):
        ms_spm.calculate("spm_unit_spm_threshold", 2026)
    # Explicitly correcting county_fips to text clears the SPM rejection
    ms_spm.set_input("county_fips", 2026, ["04013", "04013"])
    assert float(ms_spm.calculate("spm_unit_spm_threshold", 2026).iloc[0]) > 0.0


def test_us_round31_regressions():
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError
    from spm_calculator.errors import SPMInputError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _year_ds(y, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids = list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # R31 #1: Populated cross-state ZIP 02861 paired with its own prefix 028 succeeds in US Simulation
    sim_02861 = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2026": "02861"},
                    "three_digit_zip_code": {"2026": "028"},
                }
            },
        }
    )
    assert sim_02861.calculate("zip_code", 2026)[0] == "02861"
    assert sim_02861.calculate("three_digit_zip_code", 2026)[0] == "028"

    # R31 #2: Dataset moves honor destination zip_code 75201 (both ZIP-only and with TX+48113)
    ms_z1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year_ds(2025, block_geoid=["360610001001000"]),
                _year_ds(2026, zip_code=["75201"]),
            ]
        )
    )
    assert ms_z1.calculate("zip_code", 2026).tolist() == ["75201"]
    assert ms_z1.calculate("county_fips", 2026).tolist() == ["48113"]
    assert float(ms_z1.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    ms_z2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year_ds(2025, block_geoid=["360610001001000"]),
                _year_ds(
                    2026,
                    state_fips=[48],
                    county_fips=["48113"],
                    zip_code=["75201"],
                ),
            ]
        )
    )
    assert ms_z2.calculate("zip_code", 2026).tolist() == ["75201"]
    assert ms_z2.calculate("county_fips", 2026).tolist() == ["48113"]

    # R31 #3: Calculating state_fips on an unlocated household does not turn cached CA into an input
    sim_unloc = Simulation(
        situation={
            "people": {
                "p": {"age": {"2026": 35}, "employment_income": {"2026": 60_000}}
            },
            "households": {"h": {"members": ["p"]}},
        }
    )
    _ = sim_unloc.calculate("state_fips", 2026)
    with pytest.raises(GeographyConflictError):
        sim_unloc.set_input("three_digit_zip_code", 2026, "890")

    # R31 #4a: Float county_fips=48113.0 keeps SPM_GEOGRAPHY_REQUIRED after reapplying TX
    ms_f = Microsimulation(
        dataset=_year_ds(2026, county_fips=np.array([48113.0], dtype=object))
    )
    with pytest.raises(SPMInputError):
        ms_f.calculate("spm_unit_spm_threshold", 2026)
    ms_f.set_input("state_code", 2026, ["TX"])
    with pytest.raises(SPMInputError):
        ms_f.calculate("spm_unit_spm_threshold", 2026)

    # R31 #4b: Correcting row 0's county_fips in a 2-HH dataset keeps row 1's type restriction
    ms_2h = Microsimulation(
        dataset=_year_ds(2026, county_fips=np.array([4013, 48113], dtype=object))
    )
    ms_2h.set_input("county_fips", 2026, ["04013", None])
    with pytest.raises(SPMInputError):
        ms_2h.calculate("spm_unit_spm_threshold", 2026)
    ms_2h.set_input("county_fips", 2026, [None, "48113"])
    assert (ms_2h.calculate("spm_unit_spm_threshold", 2026).values > 0).all()

    # R31 #5: to_input_dataframe() export & reload preserves postal ZIP 66036 and Guam territory
    sim_ks = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 12_000},
                    "pre_subsidy_rent": {"2026": 18_000},
                }
            },
            "spm_units": {
                "s": {"members": ["p"], "receives_housing_assistance": {"2026": True}}
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2026": "66036"},
                    "bedrooms": {"2026": 2},
                }
            },
        }
    )
    ha_ks = float(sim_ks.calculate("housing_assistance", 2026)[0])
    df_ks = sim_ks.to_input_dataframe()
    assert df_ks["zip_code__2026"].tolist() == ["66036"]
    df_ks_reload = df_ks.copy()
    for id_col in (
        "person_id",
        "household_id",
        "family_id",
        "tax_unit_id",
        "spm_unit_id",
        "marital_unit_id",
        "person_household_id",
        "person_family_id",
        "person_tax_unit_id",
        "person_spm_unit_id",
        "person_marital_unit_id",
    ):
        df_ks_reload[f"{id_col}__2026"] = [1]
    reloaded_ks = Microsimulation(dataset=df_ks_reload)
    assert reloaded_ks.calculate("zip_code", 2026).tolist() == ["66036"]
    assert float(
        reloaded_ks.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(ha_ks, abs=0.01)

    sim_gu = Simulation(
        situation={
            "people": {
                "p": {"age": {"2026": 35}, "employment_income": {"2026": 60_000}}
            },
            "households": {"h": {"members": ["p"], "state_code": {"2026": "GU"}}},
        }
    )
    df_gu = sim_gu.to_input_dataframe()
    assert df_gu["state_fips__2026"].tolist() == [66]
    df_gu_reload = df_gu.copy()
    for id_col in (
        "person_id",
        "household_id",
        "family_id",
        "tax_unit_id",
        "spm_unit_id",
        "marital_unit_id",
        "person_household_id",
        "person_family_id",
        "person_tax_unit_id",
        "person_spm_unit_id",
        "person_marital_unit_id",
    ):
        df_gu_reload[f"{id_col}__2026"] = [1]
    reloaded_gu = Microsimulation(dataset=df_gu_reload)
    assert reloaded_gu.calculate("state_code_str", 2026).tolist() == ["GU"]
    assert float(
        reloaded_gu.calculate("state_income_tax", 2026).iloc[0]
    ) == pytest.approx(0.0)


def test_us_round32_regressions():
    """Round-32 regressions:
    1. ZIP-only dataset moves to/from territories (Manhattan -> Guam 96910, Guam -> NYC 10001).
    2. ZIP+4 dataset move (Manhattan -> 75201-1234 Dallas, TX).
    3. Exporting inferred territory inputs in a two-household dataset keeps 2026 Guam inferred on reload.
    4. Integral float county_fips=18097.0 resolves Marion County, IN in geographic formulas
       (while keeping SPM input-type rejection intact).
    5. Public StateCode enum values AA, AE, AP, and PW resolve cleanly with $3,820 federal tax
       and $0 state income tax on $50,000 wages, while American Samoa (AS) remains rejected.
    """
    import numpy as np
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    nyc_bg = resolve_block_geoid({"zip_code": "10001"}).block_geoid

    # 1a. Manhattan -> Guam 96910 ZIP-only dataset move
    ms_to_gu = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=[nyc_bg]),
                _year(2026, zip_code=["96910"]),
            ]
        )
    )
    assert ms_to_gu.calculate("state_code_str", 2026).tolist() == ["GU"]
    assert ms_to_gu.calculate("county_fips", 2026).tolist() == ["66010"]
    assert float(ms_to_gu.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 1b. Guam -> NYC 10001 ZIP-only dataset move
    ms_to_ny = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, state_fips=[66], county_fips=["66010"], zip_code=["96910"]),
                _year(2026, zip_code=["10001"]),
            ]
        )
    )
    assert ms_to_ny.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms_to_ny.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(
        2_643.0, abs=5.0
    )
    assert float(ms_to_ny.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )

    # 2. Manhattan -> Dallas 75201-1234 ZIP+4 dataset move
    ms_zip4 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=[nyc_bg]),
                _year(2026, zip_code=["75201-1234"]),
            ]
        )
    )
    assert ms_zip4.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms_zip4.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms_zip4.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 3. Two-HH export & reload keeps inferred 2026 Guam location editable from 2025
    sim_two = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {"2025": 35, "2026": 36},
                    "employment_income": {"2025": 60_000, "2026": 60_000},
                },
                "p1": {
                    "age": {"2025": 40, "2026": 41},
                    "employment_income": {"2025": 50_000, "2026": 50_000},
                },
            },
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "zip_code": {"2025": "96910"}},
                "h1": {
                    "members": ["p1"],
                    "state_code": {"2025": "CA", "2026": "TX"},
                },
            },
        }
    )
    df_two = sim_two.to_input_dataframe()
    df_two_reload = df_two.copy()
    for y_suf in ("2025", "2026"):
        for id_col in (
            "person_id",
            "household_id",
            "family_id",
            "tax_unit_id",
            "spm_unit_id",
            "marital_unit_id",
            "person_household_id",
            "person_family_id",
            "person_tax_unit_id",
            "person_spm_unit_id",
            "person_marital_unit_id",
        ):
            df_two_reload[f"{id_col}__{y_suf}"] = [1, 2]
    ms_two = Microsimulation(dataset=df_two_reload)
    assert ms_two.calculate("state_code_str", 2026).tolist() == ["GU", "TX"]
    assert ms_two.calculate("zip_code", 2026).tolist()[0] == "96910"
    ca_bg_h1 = str(ms_two.calculate("block_geoid", 2025).iloc[1])
    ms_two.set_input("block_geoid", 2025, np.array([nyc_bg, ca_bg_h1]))
    assert ms_two.calculate("state_code_str", 2026).tolist() == ["NY", "TX"]
    ny_plus_nyc = float(ms_two.calculate("ny_income_tax", 2026).iloc[0]) + float(
        ms_two.calculate("nyc_income_tax", 2026).iloc[0]
    )
    assert ny_plus_nyc == pytest.approx(4_358.49, abs=5.0)

    # 4. Integral float county_fips=18097.0 resolves Marion County, IN in formulas
    ms_float_cf = Microsimulation(
        dataset=_year(2026, state_fips=[18], county_fips=[18097.0])
    )
    assert ms_float_cf.calculate("county_str", 2026).tolist() == ["MARION_COUNTY_IN"]
    assert float(ms_float_cf.calculate("in_county_tax", 2026).iloc[0]) == pytest.approx(
        1_191.80, abs=1.0
    )

    # 5. AA, AE, AP, and PW resolve cleanly; AS stays rejected
    for code in ("AA", "AE", "AP", "PW"):
        sim_code = Simulation(
            situation={
                "people": {
                    "p": {"age": {2026: 35}, "employment_income": {2026: 50_000}}
                },
                "families": {"f": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
                "tax_units": {"t": {"members": ["p"]}},
                "spm_units": {"s": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {2026: code}}},
            }
        )
        assert str(sim_code.calculate("state_code", 2026).decode_to_str()[0]) == code
        assert str(sim_code.calculate("state_name", 2026).decode_to_str()[0]) == code
        assert str(sim_code.calculate("state_code_str", 2026)[0]) == code
        assert float(sim_code.calculate("income_tax", 2026)[0]) == pytest.approx(
            3_820.0, abs=1.0
        )
        assert float(sim_code.calculate("state_income_tax", 2026)[0]) == pytest.approx(
            0.0
        )

    with pytest.raises(GeographyConflictError):
        resolve_block_geoid({"state_code": "AS"})


def test_us_round33_regressions():
    """Round-33 regressions:
    1. Dataset reconciliation rejects unsupported territory ZIP 96799, float county_fips 60010.0,
       and conflicting territory+continental pairs (GU + Manhattan ZIP 10001).
    2. three_digit_zip_code='752' dataset move leaves Manhattan for Texas ($0 NY/NYC tax).
    3. ZIP-only dataset without prior block (2025 '10001' -> 2026 '75201') resolves NY -> TX
       and keeps 2026 TX after a 2025 block edit.
    4. Dataset rejects invalid explicit block_geoid='999999999999999'.
    5. Carrying a neighboring household's county_fips preserves float county_fips=18097.0
       so SPM still raises SPMInputError on the float row.
    6. Military (AA/AE/AP) household to_input_dict() reloads cleanly via Simulation(situation=...).
    """
    import numpy as np
    import pandas as pd
    from spm_calculator.errors import SPMInputError
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    nyc_bg = resolve_block_geoid({"zip_code": "10001"}).block_geoid

    # 1. Dataset territory validation (AS ZIP 96799, float 60010.0, GU + Manhattan 10001)
    for bad_2026 in (
        {"zip_code": ["96799"]},
        {"county_fips": [60010.0]},
        {"state_code": ["GU"], "zip_code": ["10001"]},
    ):
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=USMultiYearDataset(
                    datasets=[
                        _year(2025, block_geoid=[nyc_bg]),
                        _year(2026, **bad_2026),
                    ]
                )
            )

    # 2. three_digit_zip_code='752' dataset move leaves Manhattan for Texas
    ms_zip3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=[nyc_bg]),
                _year(2026, three_digit_zip_code=["752"]),
            ]
        )
    )
    assert ms_zip3.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms_zip3.calculate("ny_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms_zip3.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 3. ZIP-only dataset without prior block (2025 '10001' -> 2026 '75201')
    ms_zonly = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, zip_code=["10001"]),
                _year(2026, zip_code=["75201"]),
            ]
        )
    )
    assert ms_zonly.calculate("state_code_str", 2025).tolist() == ["NY"]
    assert ms_zonly.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms_zonly.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )
    ms_zonly.set_input("block_geoid", 2025, np.array([nyc_bg]))
    assert ms_zonly.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms_zonly.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 4. Invalid explicit block_geoid rejected in dataset
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_year(2026, block_geoid=["999999999999999"]))

    # 5. Neighboring HH carry preserves float county_fips=18097.0 for SPM rejection
    def _two_hh_year(y: int, county_fips_vals: list):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1, 2]}) for u in units}
        frames["household"] = pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "state_fips": [18, 18],
                "county_fips": pd.Series(county_fips_vals, dtype=object),
            }
        )
        person = pd.DataFrame(
            {
                "person_id": [1, 2],
                "age": [35.0, 40.0],
                "employment_income": [60_000.0, 50_000.0],
                **{f"person_{u}_id": [1, 2] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    ms_float_pair = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _two_hh_year(2025, ["18097", "18089"]),
                _two_hh_year(2026, [18097.0, None]),
            ]
        )
    )
    assert ms_float_pair.calculate("county_str", 2026).tolist() == [
        "MARION_COUNTY_IN",
        "LAKE_COUNTY_IN",
    ]
    with pytest.raises(SPMInputError):
        ms_float_pair.calculate("spm_unit_spm_threshold", 2026)

    # 6. Military (AA/AE/AP) to_input_dict() reloads cleanly
    for code in ("AA", "AE", "AP"):
        sim_mil = Simulation(
            situation={
                "people": {
                    "p": {"age": {2026: 35}, "employment_income": {2026: 50_000}}
                },
                "families": {"f": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
                "tax_units": {"t": {"members": ["p"]}},
                "spm_units": {"s": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_name": {2026: code}}},
            }
        )
        reloaded_mil = Simulation(situation=sim_mil.to_input_dict())
        assert (
            str(reloaded_mil.calculate("state_code", 2026).decode_to_str()[0]) == code
        )
        assert float(reloaded_mil.calculate("income_tax", 2026)[0]) == pytest.approx(
            3_820.0, abs=1.0
        )
        assert float(
            reloaded_mil.calculate("state_income_tax", 2026)[0]
        ) == pytest.approx(0.0)


def test_us_round34_regressions():
    """Round-34 regressions:
    1. Symmetric territory validation (NY + 96910, GU + 36061, zip_code=96799.0, county_fips='60010.0').
    2. block_geoid='UNKNOWN' does not suppress a valid 2026 zip_code='75201' move.
    3. Ambiguous three_digit_zip_code='969' move raises GeographyConflictError in datasets.
    4. Historical 2025 block edit does not erase 2027 Dallas geography when 2027 cache is warm.
    5. Null block_geoid=[None, '48113...'] preserves NYC county fallback ($1,715.49 NYC tax).
    """
    import numpy as np
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    nyc_bg = resolve_block_geoid({"zip_code": "10001"}).block_geoid
    la_bg = "060372392021007"
    dallas_bg = "481130005021008"

    # 1. Symmetric territory conflicts + float ZIP / string-float county
    for bad in (
        {"state_code": ["NY"], "zip_code": ["96910"]},
        {"state_code": ["GU"], "county_fips": ["36061"]},
        {"zip_code": [96799.0]},
        {"county_fips": ["60010.0"]},
    ):
        with pytest.raises(GeographyConflictError):
            Microsimulation(dataset=_year(2026, **bad))

    # 2. block_geoid='UNKNOWN' + zip_code='75201' resolves Dallas ($0)
    ms_unk_bg = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=[nyc_bg]),
                _year(2026, block_geoid=["UNKNOWN"], zip_code=["75201"]),
            ]
        )
    )
    assert ms_unk_bg.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(
        ms_unk_bg.calculate("state_income_tax", 2026).iloc[0]
    ) == pytest.approx(0.0)

    # 3. Ambiguous three_digit_zip_code='969' move raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _year(2025, block_geoid=[nyc_bg]),
                    _year(2026, three_digit_zip_code=["969"]),
                ]
            )
        )

    # 4. Warm 2027 cache does not get erased when editing 2025 block to LA
    ms_warm = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, zip_code=["10001"]),
                _year(2026, zip_code=["75201"]),
                _year(2027),
            ]
        )
    )
    assert float(ms_warm.calculate("state_income_tax", 2027).iloc[0]) == pytest.approx(
        0.0
    )
    ms_warm.set_input("block_geoid", 2025, np.array([la_bg]))
    assert ms_warm.calculate("state_code_str", 2027).tolist() == ["TX"]
    assert float(ms_warm.calculate("state_income_tax", 2027).iloc[0]) == pytest.approx(
        0.0
    )

    # 5. Mixed [None, dallas_bg] activates NYC county fallback ($1,715.49 NYC tax)
    units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
    frames = {u: pd.DataFrame({f"{u}_id": [1, 2]}) for u in units}
    frames["household"] = pd.DataFrame(
        {
            "household_id": [1, 2],
            "household_weight": [1.0, 1.0],
            "block_geoid": pd.Series([None, dallas_bg], dtype=object),
            "county_fips": ["36061", "48113"],
            "state_fips": [36, 48],
        }
    )
    person = pd.DataFrame(
        {
            "person_id": [1, 2],
            "age": [35.0, 35.0],
            "employment_income": [60_000.0, 60_000.0],
            **{f"person_{u}_id": [1, 2] for u in units},
        }
    )
    ms_null_bg = Microsimulation(
        dataset=USSingleYearDataset(time_period=2026, person=person, **frames)
    )
    assert bool(ms_null_bg.calculate("in_nyc", 2026).iloc[0]) is True
    assert float(ms_null_bg.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )


def test_us_round35_regressions():
    """Round 35 US regressions (#1-#4)."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. Single-period USMultiYearDataset reconciles ZIP 75201 -> TX ($0 tax),
    #    rejects NY + Guam 96910, and rejects ambiguous ZIP3 969
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(datasets=[_year(2026, zip_code=["75201"])])
    )
    assert ms1.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms1.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    for bad_single in (
        {"state_code": ["NY"], "zip_code": ["96910"]},
        {"three_digit_zip_code": ["969"]},
    ):
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=USMultiYearDataset(datasets=[_year(2026, **bad_single)])
            )

    # 2. Multi-year loader rejects incompatible postal constraints
    nyc_bg = resolve_block_geoid({"zip_code": "10001"}).block_geoid
    for bad_postal in (
        {"state_code": ["NY"], "zip_code": ["75201"]},
        {"zip_code": ["75201"], "three_digit_zip_code": ["100"]},
    ):
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=USMultiYearDataset(
                    datasets=[
                        _year(2025, block_geoid=[nyc_bg]),
                        _year(2026, **bad_postal),
                    ]
                )
            )

    # 3. Reading cached 2026 block before setting 2026 state_code="KS" preserves ZIP 66036 SAFMR ($15,120)
    def _mk_ks_sim():
        return Simulation(
            situation={
                "people": {
                    "a": {"age": {2025: 35, 2026: 36}},
                    "c": {"age": {2025: 8, 2026: 9}},
                },
                "families": {"f": {"members": ["a", "c"]}},
                "marital_units": {"m": {"members": ["a"]}},
                "tax_units": {"t": {"members": ["a", "c"]}},
                "spm_units": {"s": {"members": ["a", "c"]}},
                "households": {
                    "h": {
                        "members": ["a", "c"],
                        "zip_code": {2025: "66036"},
                        "bedrooms": {2025: 2, 2026: 2},
                    }
                },
            }
        )

    sim_cold = _mk_ks_sim()
    sim_cold.set_input("state_code", 2026, "KS")
    sim_warm = _mk_ks_sim()
    _ = sim_warm.calculate("block_geoid", 2026)
    sim_warm.set_input("state_code", 2026, "KS")
    assert sim_cold.calculate("zip_code", 2026).tolist() == ["66036"]
    assert sim_warm.calculate("zip_code", 2026).tolist() == ["66036"]
    assert float(
        sim_cold.calculate("small_area_fair_market_rent", 2026)[0]
    ) == pytest.approx(15_120.0, abs=1.0)
    assert float(
        sim_warm.calculate("small_area_fair_market_rent", 2026)[0]
    ) == pytest.approx(15_120.0, abs=1.0)

    # 4. place_fips=["UNKNOWN", "19000"] on unanchored Manhattan row preserves NYC county fallback ($1,715.49)
    dallas_bg = resolve_block_geoid({"zip_code": "75201"}).block_geoid
    units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
    frames = {u: pd.DataFrame({f"{u}_id": [1, 2]}) for u in units}
    frames["household"] = pd.DataFrame(
        {
            "household_id": [1, 2],
            "household_weight": [1.0, 1.0],
            "block_geoid": pd.Series([None, dallas_bg], dtype=object),
            "place_fips": ["UNKNOWN", "19000"],
            "county_fips": ["36061", "48113"],
            "state_fips": [36, 48],
        }
    )
    person = pd.DataFrame(
        {
            "person_id": [1, 2],
            "age": [35.0, 35.0],
            "employment_income": [60_000.0, 60_000.0],
            **{f"person_{u}_id": [1, 2] for u in units},
        }
    )
    ms_unk_place = Microsimulation(
        dataset=USSingleYearDataset(time_period=2026, person=person, **frames)
    )
    assert bool(ms_unk_place.calculate("in_nyc", 2026).iloc[0]) is True
    assert float(
        ms_unk_place.calculate("nyc_income_tax", 2026).iloc[0]
    ) == pytest.approx(1_715.49, abs=5.0)


def test_us_round36_regressions():
    """Round 36 US regressions (#2-#4; #5 covered by test_locality_sales_tax_rates)."""
    import pandas as pd
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 2. place_fips="UNKNOWN" is treated as blank (preserves 2025 NYC -> 2026 $1,715.49 NYC tax
    #    and allows unanchored Manhattan row with zip_code="10001")
    ms2a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, zip_code=["10001"]),
                _year(2026, place_fips=["UNKNOWN"]),
            ]
        )
    )
    assert bool(ms2a.calculate("in_nyc", 2026).iloc[0]) is True
    assert float(ms2a.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )
    ms2b = Microsimulation(
        dataset=_year(2026, zip_code=["10001"], place_fips=["UNKNOWN"])
    )
    assert bool(ms2b.calculate("in_nyc", 2026).iloc[0]) is True

    # 3. Repeated full ZIP 75201 + conflicting ZIP3 100 raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _year(2025, zip_code=["75201"]),
                    _year(2026, zip_code=["75201"], three_digit_zip_code=["100"]),
                ]
            )
        )

    # 4. Flat situation with state_code="GU" and three_digit_zip_code="969" resolves cleanly
    sb = SimulationBuilder()
    sb.set_default_period(2026)
    sim_gu = sb.build_from_dict(
        system,
        {
            "age": {2026: 35},
            "state_code": {2026: "GU"},
            "three_digit_zip_code": {2026: "969"},
        },
    )
    assert str(sim_gu.calculate("state_code_str", 2026)[0]) == "GU"
    assert str(sim_gu.calculate("three_digit_zip_code", 2026)[0]) == "969"


def test_us_round37_regressions():
    """Round 37 US regressions (#1-#2)."""
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, **geo):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(household_weight=[1.0], **geo)
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1a. 2025 Dallas block -> 2026 Manhattan tract resolves Manhattan ($1,715.49 NYC tax)
    ms1a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=["481130005021008"]),
                _year(2026, tract_geoid=["36061005800"]),
            ]
        )
    )
    assert ms1a.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms1a.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )

    # 1b. First-year dataset row with only NYC place_fips="3651000" resolves NYC ($1,715.49)
    ms1b = Microsimulation(dataset=_year(2026, place_fips=["3651000"]))
    assert ms1b.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms1b.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )

    # 2. Authoritative Dallas block overrides stale state_code="GU" without conflict error
    ms2 = Microsimulation(
        dataset=_year(
            2026,
            block_geoid=["481130005021008"],
            county_fips=["48113"],
            state_code=["GU"],
        )
    )
    assert ms2.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms2.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(0.0)


def test_us_round38_regressions():
    """Round 38 US regressions (#2-#4)."""
    import numpy as np
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, n: int = 1, weights=None, **geo):
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=weights if weights is not None else [1.0] * n, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [60_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 2. Nullable numeric tract_geoid column [36061005800.0, NaN] resolves row 0 to Manhattan ($1,715.49)
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, n=2, block_geoid=["481130005021008", "481130005021008"]),
                _year(2026, n=2, tract_geoid=[36061005800.0, float("nan")]),
            ]
        )
    )
    assert ms2.calculate("state_code_str", 2026).tolist() == ["NY", "TX"]
    assert float(ms2.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        1_715.49, abs=5.0
    )
    assert float(ms2.calculate("nyc_income_tax", 2026).iloc[1]) == pytest.approx(0.0)

    # 3a. Standalone NYC school_district="3620580" and congressional_district_geoid=3612 resolve NYC ($1,715.49)
    for kw in (
        {"school_district": ["3620580"]},
        {"congressional_district_geoid": [3612]},
    ):
        ms3 = Microsimulation(dataset=_year(2026, **kw))
        assert ms3.calculate("state_code_str", 2026).tolist() == ["NY"]
        assert float(ms3.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
            1_715.49, abs=5.0
        )

    # 3b. NYC ZIP 10001 + Dallas ZCTA 75201 raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_year(2026, zip_code=["10001"], zcta=["75201"]))

    # 3c. Guam + Manhattan tract raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_year(2026, state_code=["GU"], tract_geoid=["36061005800"])
        )

    # 4. Historical 2025 block edit to Dallas does NOT overwrite explicit 2026 state_code="NY" ($2,643)
    ms4 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=["360610058001000"], state_code=["NY"]),
                _year(2026, state_code=["NY"]),
            ]
        )
    )
    ms4.set_input("block_geoid", 2025, np.array(["481130005021008"]))
    assert ms4.calculate("state_code_str", 2025).tolist() == ["TX"]
    assert ms4.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms4.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        2_643.0, abs=10.0
    )

    # 4b. DataFrame export & reload preserves explicit 2026 state constraint across 2025 Dallas edit
    ms4_src = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(2025, block_geoid=["360610058001000"], state_code=["NY"]),
                _year(2026, state_code=["NY"]),
            ]
        )
    )
    df4 = ms4_src.to_input_dataframe().copy()
    for y_suf in ("2025", "2026"):
        for id_col in (
            "person_id",
            "household_id",
            "family_id",
            "tax_unit_id",
            "spm_unit_id",
            "marital_unit_id",
            "person_household_id",
            "person_family_id",
            "person_tax_unit_id",
            "person_spm_unit_id",
            "person_marital_unit_id",
        ):
            df4[f"{id_col}__{y_suf}"] = [1]
    reloaded4 = Microsimulation(dataset=df4)
    reloaded4.set_input("block_geoid", 2025, np.array(["481130005021008"]))
    assert reloaded4.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(
        reloaded4.calculate("state_income_tax", 2026).iloc[0]
    ) == pytest.approx(2_643.0, abs=10.0)

    # 4c. Subsampling remaps _dataset_year_geo_constraints cleanly
    ms4_sub = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _year(
                    2025,
                    n=2,
                    weights=[0.0, 1.0],
                    block_geoid=["360610058001000", "360610058001000"],
                    state_code=["NY", "NY"],
                ),
                _year(2026, n=2, weights=[0.0, 1.0], state_code=["NY", "NY"]),
            ]
        )
    )
    ms4_sub.subsample(1)
    ms4_sub.set_input("block_geoid", 2025, np.array(["481130005021008"]))
    assert ms4_sub.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms4_sub.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        2_643.0, abs=10.0
    )


def test_us_round39_regressions():
    """Round 39 US regressions (#2-#3)."""
    import numpy as np
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, n: int = 1, weights=None, income=60_000.0, **geo):
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=weights if weights is not None else [1.0] * n, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [income] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 2. Mixed 2026 row (carried Manhattan + moved Armed Forces AE) keeps row 0 inferred across export & subsample
    ds2 = USMultiYearDataset(
        datasets=[
            _year(
                2025,
                n=2,
                weights=[1.0, 0.0],
                block_geoid=["360610058001000", "481130005021008"],
            ),
            _year(
                2026,
                n=2,
                weights=[1.0, 0.0],
                block_geoid=["", ""],
                tract_geoid=["", ""],
                state_code_str=["", "AE"],
            ),
        ]
    )
    ms2_src = Microsimulation(dataset=ds2)
    df2 = ms2_src.to_input_dataframe().copy()
    for y_suf in ("2025", "2026"):
        for id_col in (
            "person_id",
            "household_id",
            "family_id",
            "tax_unit_id",
            "spm_unit_id",
            "marital_unit_id",
            "person_household_id",
            "person_family_id",
            "person_tax_unit_id",
            "person_spm_unit_id",
            "person_marital_unit_id",
        ):
            df2[f"{id_col}__{y_suf}"] = [1, 2]
    ms2_re = Microsimulation(dataset=df2)
    ms2_re.set_input(
        "block_geoid", 2025, np.array(["481130005021008", "481130005021008"])
    )
    assert ms2_re.calculate("state_code_str", 2026).tolist() == ["TX", "AE"]
    assert float(ms2_re.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )
    assert float(ms2_re.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    ms2_sub = Microsimulation(dataset=ds2)
    ms2_sub.subsample(1)
    ms2_sub.set_input("block_geoid", 2025, np.array(["481130005021008"]))
    assert ms2_sub.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms2_sub.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )
    assert float(ms2_sub.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(
        0.0
    )

    # 3a. Unanchored dataset row with state_code="NY" + NYC place_fips="3651000" resolves NYC county (not Albany)
    units3 = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
    frames3 = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units3}
    frames3["spm_unit"]["receives_housing_assistance"] = [True]
    frames3["household"] = frames3["household"].assign(
        household_weight=[1.0],
        state_code=["NY"],
        place_fips=["3651000"],
        bedrooms=[2],
        tenant_pays_utilities=[False],
    )
    person3 = pd.DataFrame(
        {
            "person_id": [1],
            "age": [35.0],
            "employment_income": [30_000.0],
            "pre_subsidy_rent": [34_000.0],
            **{f"person_{u}_id": [1] for u in units3},
        }
    )
    ms3a = Microsimulation(
        dataset=USSingleYearDataset(time_period=2026, person=person3, **frames3)
    )
    assert str(ms3a.calculate("county_fips", 2026).iloc[0]) in {
        "36005",
        "36047",
        "36061",
        "36081",
        "36085",
    }
    assert float(ms3a.calculate("housing_assistance", 2026).iloc[0]) == pytest.approx(
        25_000.0, abs=10.0
    )

    # 3b. Guam + NYC CBSA 35620 raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_year(2026, state_code=["GU"], cbsa_code=["35620"]))


def test_us_round40_regressions():
    """Round 40 US regressions (#1-#2)."""
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _year(y: int, n: int = 1, weights=None, income=60_000.0, **geo):
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=weights if weights is not None else [1.0] * n, **geo
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [35.0] * n,
                "employment_income": [income] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=y, person=person, **frames)

    # 1. Subsampling mixed 2026 dataset retaining explicit Armed Forces AE row keeps AE ($0 taxes)
    ds1 = USMultiYearDataset(
        datasets=[
            _year(
                2025,
                n=2,
                weights=[0.0, 1.0],
                block_geoid=["360610058001000", "360610058001000"],
            ),
            _year(
                2026,
                n=2,
                weights=[0.0, 1.0],
                block_geoid=["", ""],
                tract_geoid=["", ""],
                state_code_str=["", "AE"],
            ),
        ]
    )
    ms1 = Microsimulation(dataset=ds1)
    ms1.subsample(1)
    assert ms1.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert float(ms1.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(0.0)
    assert float(ms1.calculate("nyc_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 2. Compatible county_fips='09001' + Bridgeport place_fips='0908000' resolves Bridgeport ($22,632 HUD)
    units2 = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
    frames2 = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units2}
    frames2["spm_unit"]["receives_housing_assistance"] = [True]
    frames2["household"] = frames2["household"].assign(
        household_weight=[1.0],
        county_fips=["09001"],
        place_fips=["0908000"],
        bedrooms=[2],
        tenant_pays_utilities=[False],
    )
    person2 = pd.DataFrame(
        {
            "person_id": [1],
            "age": [35.0],
            "employment_income": [25_000.0],
            "pre_subsidy_rent": [34_000.0],
            **{f"person_{u}_id": [1] for u in units2},
        }
    )
    ms2 = Microsimulation(
        dataset=USSingleYearDataset(time_period=2026, person=person2, **frames2)
    )
    assert str(ms2.calculate("place_fips", 2026).iloc[0]).endswith("08000")
    assert float(ms2.calculate("housing_assistance", 2026).iloc[0]) == pytest.approx(
        22_632.0, abs=10.0
    )


def test_us_round41_regressions():
    """Round 41 US regressions (#2): 3-digit county_fips + place_fips and conflicting county+place."""
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USSingleYearDataset

    def _hud_ds(county_fips_val, place_fips_val, state_code_val="IL"):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = [True]
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            state_code=[state_code_val],
            county_fips=[county_fips_val],
            place_fips=[place_fips_val],
            bedrooms=[2],
            tenant_pays_utilities=[False],
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [25_000.0],
                "pre_subsidy_rent": [34_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=2026, person=person, **frames)

    # 3-digit county_fips="099" + IL + Millington place "1749308" anchors in LaSalle (17099), not Kendall
    ms_3 = Microsimulation(dataset=_hud_ds("099", "1749308"))
    ms_5 = Microsimulation(dataset=_hud_ds("17099", "1749308"))
    assert str(ms_3.calculate("county_fips", 2026).iloc[0]) == "17099"
    assert float(ms_3.calculate("housing_assistance", 2026).iloc[0]) == pytest.approx(
        float(ms_5.calculate("housing_assistance", 2026).iloc[0]), abs=1.0
    )

    # Conflicting 5-digit county_fips + place_fips raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_hud_ds("17031", "1749308"))


def test_us_round42_regressions():
    """Round 42 US regressions (#1-#3): ZIP3 passthrough, multi-year county-place conflict, county-only move."""
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_year(
        year: int,
        *,
        employment_income: float = 25_000.0,
        pre_subsidy_rent: float = 34_000.0,
        receives_housing_assistance: bool = True,
        **geo,
    ):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = [
            receives_housing_assistance
        ]
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            bedrooms=[2],
            tenant_pays_utilities=[False],
            **geo,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [employment_income],
                "pre_subsidy_rent": [pre_subsidy_rent],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1. Single-year dataset with only three_digit_zip_code="090" (AE) or "008" (VI)
    ms_ae = Microsimulation(dataset=_mk_year(2026, three_digit_zip_code=["090"]))
    assert ms_ae.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert int(ms_ae.calculate("state_fips", 2026).iloc[0]) == 0
    assert float(ms_ae.calculate("housing_assistance", 2026).iloc[0]) == 0.0

    ms_vi = Microsimulation(dataset=_mk_year(2026, three_digit_zip_code=["008"]))
    assert ms_vi.calculate("state_code_str", 2026).tolist() == ["VI"]
    assert int(ms_vi.calculate("state_fips", 2026).iloc[0]) == 78
    assert float(ms_vi.calculate("housing_assistance", 2026).iloc[0]) == 0.0

    # Multi-year transition CA block -> 090 (AE) -> 008 (VI)
    ca_block = resolve_block_geoid({"state_code": "CA"}).block_geoid
    ms_multi_z3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_year(2025, block_geoid=[ca_block]),
                _mk_year(2026, three_digit_zip_code=["090"]),
                _mk_year(2027, three_digit_zip_code=["008"]),
            ]
        )
    )
    assert ms_multi_z3.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert ms_multi_z3.calculate("state_code_str", 2027).tolist() == ["VI"]
    assert float(ms_multi_z3.calculate("housing_assistance", 2026).iloc[0]) == 0.0

    # 2. Multi-year dataset with prior Cook County block + conflicting 2026 Cook + Millington raises
    cook_block = resolve_block_geoid({"county_fips": "17031"}).block_geoid
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_year(2025, block_geoid=[cook_block]),
                    _mk_year(2026, county_fips=["17031"], place_fips=["1749308"]),
                ]
            )
        )

    # 3. 2025 Manhattan -> 2026 Westchester-only matches single-year Westchester (no invented Yonkers)
    ms_single_west = Microsimulation(
        dataset=_mk_year(
            2026,
            employment_income=60_000.0,
            receives_housing_assistance=False,
            state_fips=[36],
            county=["WESTCHESTER_COUNTY_NY"],
        )
    )
    ms_multi_west = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_year(
                    2025,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _mk_year(
                    2026,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county=["WESTCHESTER_COUNTY_NY"],
                ),
            ]
        )
    )
    assert bool(ms_multi_west.calculate("in_yonkers", 2026).iloc[0]) is False
    assert float(
        ms_multi_west.calculate("combined_sales_tax_rate", 2026).iloc[0]
    ) == pytest.approx(
        float(ms_single_west.calculate("combined_sales_tax_rate", 2026).iloc[0]),
        abs=1e-6,
    )
    assert float(ms_multi_west.calculate("ny_yonkers_income_tax", 2026).iloc[0]) == 0.0


def test_us_round43_regressions():
    """Round 43 US regressions (6 P1s): 3-digit county move, later place edit, passthrough conflict, standalone state-county conflict, reasserting state on county-only row, invalid county axis ordinals."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(
        year: int,
        *,
        employment_income: float = 25_000.0,
        pre_subsidy_rent: float = 34_000.0,
        receives_housing_assistance: bool = True,
        **geo,
    ):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = [
            receives_housing_assistance
        ]
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            bedrooms=[2],
            tenant_pays_utilities=[False],
            **geo,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [employment_income],
                "pre_subsidy_rent": [pre_subsidy_rent],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1. Move from Cook block 170310101001000 in 2025 to 3-digit county_fips="099" in 2026 stays in IL (17099), not CA
    ms_3d = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["170310101001000"]),
                _mk_yr(2026, county_fips=["099"]),
            ]
        )
    )
    ms_5d = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["170310101001000"]),
                _mk_yr(2026, county_fips=["17099"]),
            ]
        )
    )
    assert ms_3d.calculate("state_code_str", 2026).tolist() == ["IL"]
    assert float(ms_3d.calculate("housing_assistance", 2026).iloc[0]) == pytest.approx(
        float(ms_5d.calculate("housing_assistance", 2026).iloc[0]), abs=1.0
    )

    # 2. 2025 Manhattan -> 2026 Westchester 36119 -> 2027 place_fips="84000" stays in Yonkers, NY (36119), not Alaska
    ms_yonk = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _mk_yr(2026, state_fips=[36], county=["WESTCHESTER_COUNTY_NY"]),
                _mk_yr(2027, place_fips=["84000"]),
            ]
        )
    )
    assert ms_yonk.calculate("county_fips", 2027).tolist() == ["36119"]
    assert ms_yonk.calculate("state_code_str", 2027).tolist() == ["NY"]
    assert float(ms_yonk.calculate("housing_assistance", 2027).iloc[0]) > 20_000.0

    # 3. Passthrough move with conflicting place raises GeographyConflictError
    ca_block = resolve_block_geoid({"state_code": "CA"}).block_geoid
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_yr(2025, block_geoid=[ca_block]),
                    _mk_yr(2026, three_digit_zip_code=["008"], place_fips=["3651000"]),
                ]
            )
        )

    # 4. Standalone dataset with conflicting state_code="NY" and county_fips="06037" raises
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, state_code=["NY"], county_fips=["06037"]))

    # 5. Reasserting NY on an unanchored Westchester county-only move does not invent Yonkers
    ms_reassert = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _mk_yr(
                    2026,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county=["WESTCHESTER_COUNTY_NY"],
                ),
            ]
        )
    )
    base_rate = float(ms_reassert.calculate("combined_sales_tax_rate", 2026).iloc[0])
    ms_reassert.set_input("state_code", 2026, ["NY"])
    assert float(
        ms_reassert.calculate("combined_sales_tax_rate", 2026).iloc[0]
    ) == pytest.approx(base_rate, abs=1e-6)
    assert float(ms_reassert.calculate("ny_yonkers_income_tax", 2026).iloc[0]) == 0.0

    # 6. Invalid county axis ordinal raises GeographyConflictError instead of defaulting to CA
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {2026: 35}}},
                "tax_units": {"t": {"members": ["p"]}},
                "families": {"f": {"members": ["p"]}},
                "spm_units": {"s": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "county",
                            "min": 1997,
                            "max": 9999,
                            "count": 2,
                            "period": 2026,
                        }
                    ]
                ],
            }
        )


def test_us_round44_regressions():
    """Round 44 US regressions (#1-#8): int16-overflow county axis, repeat NY/TX reassert, place-only move, unanchored 3-digit county move, conflicting state aliases, military+flag conflict, VI island-ZIP conflict."""
    import numpy as np
    import pandas as pd
    from spm_calculator.errors import SPMInputError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(
        year: int,
        *,
        employment_income: float = 25_000.0,
        pre_subsidy_rent: float = 34_000.0,
        receives_housing_assistance: bool = True,
        **geo,
    ):
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["spm_unit"]["receives_housing_assistance"] = [
            receives_housing_assistance
        ]
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            bedrooms=[2],
            tenant_pays_utilities=[False],
            **geo,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [employment_income],
                "pre_subsidy_rent": [pre_subsidy_rent],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1. County axis > 65535 (would overflow int16 to 1..2) raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {2026: 35}}},
                "tax_units": {"t": {"members": ["p"]}},
                "families": {"f": {"members": ["p"]}},
                "spm_units": {"s": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "county",
                            "min": 65537,
                            "max": 65538,
                            "count": 2,
                            "period": 2026,
                        }
                    ]
                ],
            }
        )

    # 2. Reasserting NY twice on unanchored Westchester move keeps 36119 and 8.480315% rate
    ms_ny2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county_fips=["36061"],
                    place_fips=["51000"],
                    in_nyc=[True],
                ),
                _mk_yr(
                    2026,
                    employment_income=60_000.0,
                    receives_housing_assistance=False,
                    state_fips=[36],
                    county=["WESTCHESTER_COUNTY_NY"],
                ),
            ]
        )
    )
    base_rate = float(ms_ny2.calculate("combined_sales_tax_rate", 2026).iloc[0])
    ms_ny2.set_input("state_code", 2026, ["NY"])
    ms_ny2.set_input("state_code", 2026, ["NY"])
    assert ms_ny2.calculate("county_fips", 2026).tolist() == ["36119"]
    assert float(
        ms_ny2.calculate("combined_sales_tax_rate", 2026).iloc[0]
    ) == pytest.approx(base_rate, abs=1e-6)
    assert float(ms_ny2.calculate("ny_yonkers_income_tax", 2026).iloc[0]) == 0.0

    # 3. Reasserting TX twice on numeric county_fips=48113.0 keeps SPMInputError
    ms_tx2 = Microsimulation(
        dataset=_mk_yr(
            2026,
            employment_income=60_000.0,
            receives_housing_assistance=False,
            county_fips=np.array([48113.0], dtype=object),
        )
    )
    ms_tx2.set_input("state_code", 2026, ["TX"])
    ms_tx2.set_input("state_code", 2026, ["TX"])
    with pytest.raises(SPMInputError):
        ms_tx2.calculate("spm_unit_spm_threshold", 2026)

    # 4. 2025 Manhattan block -> 2026 place_fips="84000" stays in NY (Yonkers 36119), not Alaska
    ms_p = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610058001000"]),
                _mk_yr(2026, place_fips=["84000"]),
            ]
        )
    )
    assert ms_p.calculate("county_fips", 2026).tolist() == ["36119"]
    assert float(ms_p.calculate("housing_assistance", 2026).iloc[0]) > 20_000.0

    # 5. Unanchored 2025 NY Westchester -> 2026 county_fips="061" + place_fips="51000" resolves to Manhattan 36061
    ms_3dp = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, state_fips=[36], county_fips=["36119"]),
                _mk_yr(2026, county_fips=["061"], place_fips=["51000"]),
            ]
        )
    )
    assert ms_3dp.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(ms_3dp.calculate("housing_assistance", 2026).iloc[0]) > 20_000.0

    # 6. Conflicting state aliases (state_fips=36 + state_code="CA") raise GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, state_fips=[36], state_code=["CA"]))

    # 7. Military move paired with local flag in_nyc=True raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_yr(2025, block_geoid=["360610058001000"]),
                    _mk_yr(2026, zip_code=["09012"], in_nyc=[True]),
                ]
            )
        )

    # 8. Standalone territorial dataset with mismatched island county (78020) and ZIP (00820) raises
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, county_fips=["78020"], zip_code=["00820"]))


def test_us_round45_regressions():
    """Round 45 regressions: grouped enum axis bounds, post-init place/3-digit county, short county alias conflict, authoritative block with state_fips+stale state_code, carried AE/VI + in_nyc=True, and VI zip+zcta conflict."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(year: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1. Grouped enum axis with count=1 following a 2-point axis rejects invalid max=65567
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p1": {"age": {"2026": 35}}},
                "families": {"f": {"members": ["p1"]}},
                "marital_units": {"m": {"members": ["p1"]}},
                "tax_units": {"t": {"members": ["p1"]}},
                "spm_units": {"s": {"members": ["p1"]}},
                "households": {"h": {"members": ["p1"]}},
                "axes": [
                    [
                        {
                            "name": "employment_income",
                            "min": 0,
                            "max": 1000,
                            "count": 2,
                            "period": "2026",
                        },
                        {
                            "name": "state_code",
                            "min": 4,
                            "max": 65567,
                            "count": 1,
                            "period": "2026",
                        },
                    ]
                ],
            }
        )

    # 2. Unanchored 2025 county_fips="36061" -> post-init set_input("place_fips", 2026, ["84000"]) resolves Yonkers 36119 (not Alaska 02198)
    ms_place = Microsimulation(dataset=_mk_yr(2025, county_fips=["36061"]))
    ms_place.set_input("place_fips", 2026, ["84000"])
    assert ms_place.calculate("county_fips", 2026).tolist() == ["36119"]
    assert ms_place.calculate("state_code_str", 2026).tolist() == ["NY"]

    # 3. Unanchored 2025 Westchester -> post-init set_input("county_fips", 2026, ["061"]) resolves Manhattan 36061
    ms_3d = Microsimulation(
        dataset=_mk_yr(2025, state_fips=[36], county_fips=["36119"])
    )
    ms_3d.set_input("county_fips", 2026, ["061"])
    assert ms_3d.calculate("county_fips", 2026).tolist() == ["36061"]

    # 4. Short 3-digit county_fips="061" conflicts with county="WESTCHESTER_COUNTY_NY"
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026,
                state_fips=[36],
                county_fips=["061"],
                county=["WESTCHESTER_COUNTY_NY"],
            )
        )

    # 5. Authoritative Dallas block with state_fips=48 + stale state_code="GU" resolves TX
    ms_auth = Microsimulation(
        dataset=_mk_yr(
            2026,
            block_geoid=["481130005021008"],
            county_fips=["48113"],
            state_fips=[48],
            state_code=["GU"],
        )
    )
    assert ms_auth.calculate("state_code_str", 2026).tolist() == ["TX"]

    # 6. Carried Armed Forces / territory row + 2026 in_nyc=True raises GeographyConflictError
    for postal in ("09012", "00820"):
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=USMultiYearDataset(
                    datasets=[
                        _mk_yr(2025, zip_code=[postal]),
                        _mk_yr(2026, in_nyc=[True]),
                    ]
                )
            )

    # 7. US VI county_fips="78010" + zip_code="00820" + incompatible zcta="00802" raises
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026, county_fips=["78010"], zip_code=["00820"], zcta=["00802"]
            )
        )


def test_us_round46_regressions():
    """Round 46 regressions: repeated stale US state alias on authoritative block, short county alias conflict & state carry, unanchored locality flag, Armed Forces short county/zip3 conflict, USVI zip+zcta rejection, flat UT+84048, and tuple axes."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(year: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1. Repeated stale state_code="NY" beside authoritative Dallas block in 2025 carries Dallas into 2026 ($0 state tax)
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_code=["NY"]),
                _mk_yr(2026, block_geoid=[""], state_code=["NY"]),
            ]
        )
    )
    assert ms1.calculate("state_code_str", 2026).tolist() == ["TX"]
    assert float(ms1.calculate("state_income_tax", 2026).iloc[0]) == pytest.approx(0.0)

    # 2a. Short county_fips="061" + conflicting county + county_str aliases raises
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026,
                county_fips=["061"],
                county=["NEW_YORK_COUNTY_NY"],
                county_str=["PLACER_COUNTY_CA"],
            )
        )

    # 2b. Short county_fips="061" + county="NEW_YORK_COUNTY_NY" in 2025 carries NY into 2026 place_fips="84000" -> Yonkers 36119
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, county_fips=["061"], county=["NEW_YORK_COUNTY_NY"]),
                _mk_yr(2026, place_fips=["84000"]),
            ]
        )
    )
    assert ms2.calculate("county_fips", 2026).tolist() == ["36119"]

    # 3a. Unanchored US dataset with state_fips=36 + in_nyc=True resolves Bronx (matching nested situation)
    ms3 = Microsimulation(
        dataset=_mk_yr(2026, state_fips=[36], in_nyc=[True], bedrooms=[2])
    )
    assert ms3.calculate("county_fips", 2026).tolist() == ["36005"]
    assert float(ms3.calculate("hud_fair_market_rent", 2026).iloc[0]) > 30_000.0

    # 3b. Unanchored US dataset with state_fips=48 + in_nyc=True raises
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, state_fips=[48], in_nyc=[True]))

    # 4. Armed Forces zip_code="09012" rejects short county_fips="061" and mismatched three_digit_zip_code="091"
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, zip_code=["09012"], county_fips=["061"]))
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(2026, zip_code=["09012"], three_digit_zip_code=["091"])
        )

    # 5. USVI dataset row rejects unsupported zcta even on same island
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026, county_fips=["78010"], zip_code=["00820"], zcta=["00823"]
            )
        )

    # 6. Flat US situation with state_code="UT" + zip_code="84048" resolves UT and preserves 84048
    sim_flat = Simulation(
        situation={
            "age": {"2026": 40},
            "state_code": {"2026": "UT"},
            "zip_code": {"2026": "84048"},
        }
    )
    assert sim_flat.calculate("state_code_str", 2026).tolist() == ["UT"]
    assert sim_flat.calculate("zip_code", 2026).tolist() == ["84048"]

    # 7a. Tuple axes validate invalid bounds and resolve valid NY axis properly
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {"2026": 40}}},
                "households": {"h": {"members": ["p"]}},
                "axes": (
                    (
                        {
                            "name": "state_code",
                            "min": 65540,
                            "max": 65540,
                            "count": 2,
                            "period": "2026",
                        },
                    ),
                ),
            }
        )
    sim_tup = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 40}}},
            "households": {"h": {"members": ["p"]}},
            "axes": (
                (
                    {
                        "name": "state_code",
                        "min": 31,
                        "max": 31,
                        "count": 2,
                        "period": "2026",
                    },
                ),
            ),
        }
    )
    assert sim_tup.calculate("state_code_str", 2026).tolist() == ["NY", "NY"]


def test_us_round47_regressions():
    """Round 47 regressions: repeated stale state aliases with new ZIP/territory/mixed aliases, prior block + later in_nyc=True, short county_fips upgrade for HUD FMR, conflicting short county_fips with in_nyc=True, and flat state_fips+short county_fips."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(year: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1a. Repeated stale state_code="NY" beside new Houston ZIP 77002 resolves Harris County 48201
    ms1a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_code=["NY"]),
                _mk_yr(2026, block_geoid=[""], state_code=["NY"], zip_code=["77002"]),
            ]
        )
    )
    assert ms1a.calculate("county_fips", 2026).tolist() == ["48201"]

    # 1b. Repeated stale state_code="GU" beside Manhattan block keeps Manhattan (no Guam move)
    ms1b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610001001001"], state_code=["GU"]),
                _mk_yr(2026, block_geoid=[""], state_code=["GU"]),
            ]
        )
    )
    assert ms1b.calculate("state_code_str", 2026).tolist() == ["NY"]
    assert float(ms1b.calculate("nyc_income_tax", 2026).iloc[0]) > 1_000.0

    # 1c. Repeated mixed aliases (TX + stale NY) beside Dallas block do not raise
    ms1c = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["481130005021008"],
                    state_code=["TX"],
                    state_name=["NY"],
                ),
                _mk_yr(2026, block_geoid=[""], state_code=["TX"], state_name=["NY"]),
            ]
        )
    )
    assert ms1c.calculate("state_code_str", 2026).tolist() == ["TX"]

    # 2. Prior Dallas block -> 2026 state_fips=36 + in_nyc=True resolves Bronx 36005 ($34,920 FMR)
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], bedrooms=[2]),
                _mk_yr(
                    2026,
                    block_geoid=[""],
                    state_fips=[36],
                    in_nyc=[True],
                    bedrooms=[2],
                ),
            ]
        )
    )
    assert ms2.calculate("county_fips", 2026).tolist() == ["36005"]
    assert float(ms2.calculate("hud_fair_market_rent", 2026).iloc[0]) > 30_000.0

    # 3. Short county_fips="061" + county="NEW_YORK_COUNTY_NY" upgrades current year to "36061" for HUD FMR
    ms3 = Microsimulation(
        dataset=_mk_yr(
            2026, county_fips=["061"], county=["NEW_YORK_COUNTY_NY"], bedrooms=[2]
        )
    )
    assert ms3.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(ms3.calculate("hud_fair_market_rent", 2026).iloc[0]) > 30_000.0

    # 4. Short county_fips="119" (Westchester) + in_nyc=True raises GeographyConflictError
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_yr(2026, county_fips=["119"], in_nyc=[True]))

    # 5. Flat situation with state_fips=36 + short county_fips="061" resolves Manhattan 36061
    sim5 = Simulation(
        situation={
            "age": {"2026": 40},
            "state_fips": {"2026": 36},
            "county_fips": {"2026": "061"},
        }
    )
    assert sim5.calculate("county_fips", 2026).tolist() == ["36061"]
    assert sim5.calculate("state_code_str", 2026).tolist() == ["NY"]


def test_us_round48_regressions():
    """Round 48 regressions: stale GU surviving Queens move, per-column stale state_name vs new state_fips, repeated stale in_nyc beside Dallas block, and short county_fips resolved against full constraints (Dallas+in_nyc+061, zip 02861+007)."""
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    def _mk_yr(year: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [35.0],
                "employment_income": [60_000.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # 1a. 2025 Manhattan + stale GU -> 2026 blank + GU + Queens ZIP 11432 -> 2027 blank + GU stays Queens
    ms1a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["360610001001001"],
                    state_code=["GU"],
                    bedrooms=[2],
                ),
                _mk_yr(
                    2026,
                    block_geoid=[""],
                    state_code=["GU"],
                    zip_code=["11432"],
                    bedrooms=[2],
                ),
                _mk_yr(2027, block_geoid=[""], state_code=["GU"], bedrooms=[2]),
            ]
        )
    )
    assert ms1a.calculate("county_fips", 2026).tolist() == ["36081"]
    assert ms1a.calculate("county_fips", 2027).tolist() == ["36081"]
    assert float(ms1a.calculate("hud_fair_market_rent", 2027).iloc[0]) > 30_000.0

    # 1b. Stale state_name="NY" beside Dallas block does NOT suppress newly supplied state_fips=36
    ms1b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_name=["NY"]),
                _mk_yr(2026, block_geoid=[""], state_fips=[36]),
            ]
        )
    )
    assert ms1b.calculate("state_code_str", 2026).tolist() == ["NY"]

    # 2. Repeated stale in_nyc=True beside Dallas block keeps Dallas in 2026 ($23,172 FMR, not Bronx)
    ms2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["481130005021008"],
                    in_nyc=[True],
                    bedrooms=[2],
                ),
                _mk_yr(2026, block_geoid=[""], in_nyc=[True], bedrooms=[2]),
            ]
        )
    )
    assert ms2.calculate("county_fips", 2026).tolist() == ["48113"]

    # 3a. 2025 Dallas -> 2026 blank + county_fips="061" + in_nyc=True resolves Manhattan 36061
    ms3a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"]),
                _mk_yr(2026, block_geoid=[""], county_fips=["061"], in_nyc=[True]),
            ]
        )
    )
    assert ms3a.calculate("county_fips", 2026).tolist() == ["36061"]

    # 3b. Single-year cross-state ZIP 02861 (MA 25005 / RI 44007) + county_fips="007" resolves RI 44007
    ms3b = Microsimulation(
        dataset=_mk_yr(2026, zip_code=["02861"], county_fips=["007"])
    )
    assert ms3b.calculate("county_fips", 2026).tolist() == ["44007"]
    assert ms3b.calculate("state_code_str", 2026).tolist() == ["RI"]


def test_us_round49_regressions():
    """Round 49 regressions #1, #2, #4, #5, #6, #7."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import Microsimulation

    # 1. Ambiguous ZIP3 028 + short county_fips='005' (matches MA 25005 and RI 44005) must raise.
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid({"three_digit_zip_code": "028", "county_fips": "005"})

    # 2. CT planning region short code '130' with ZIP3 '063' resolves to 090116501001003.
    res_ct = resolve_block_geoid({"three_digit_zip_code": "063", "county_fips": "130"})
    assert res_ct.block_geoid == "090116501001003"
    assert res_ct.county_fips == "09011"

    def _mk_yr(yr: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [40.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=yr, person=person, **frames)

    # 4. Prior coarse state_code="TX" (2025) + 2026 county_fips="061", in_nyc=True -> Manhattan 36061.
    ms4 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, state_code=["TX"]),
                _mk_yr(2026, county_fips=["061"], in_nyc=[True]),
            ]
        )
    )
    assert ms4.calculate("county_fips", 2026).tolist() == ["36061"]
    assert ms4.calculate("state_code_str", 2026).tolist() == ["NY"]

    # 5. Dallas block + stale state_name="NY" (2025) -> Guam ZIP 96910 + repeated state_name="NY"
    # (2026) -> empty block + repeated state_name="NY" (2027) stays Guam 66010 with state_code GU.
    ms5 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_name=["NY"]),
                _mk_yr(2026, block_geoid=[""], zip_code=["96910"], state_name=["NY"]),
                _mk_yr(2027, block_geoid=[""], state_name=["NY"]),
            ]
        )
    )
    assert ms5.calculate("state_code", 2026).tolist() == ["GU"]
    assert ms5.calculate("county_fips", 2026).tolist() == ["66010"]
    assert ms5.calculate("state_code", 2027).tolist() == ["GU"]
    assert ms5.calculate("county_fips", 2027).tolist() == ["66010"]

    # 6a. Stale in_nyc=True retired by intervening explicit in_nyc=False -> 2027 in_nyc=True moves to NYC.
    ms6a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], in_nyc=[True]),
                _mk_yr(2026, block_geoid=[""], in_nyc=[False]),
                _mk_yr(2027, block_geoid=[""], in_nyc=[True]),
            ]
        )
    )
    assert ms6a.calculate("county_fips", 2026).tolist() == ["48113"]
    assert ms6a.calculate("county_fips", 2027).tolist() == ["36005"]

    # 6b. Stale state_name="NY" retired by intervening explicit state_name="TX" -> 2027 state_name="NY" moves to NY.
    ms6b = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_name=["NY"]),
                _mk_yr(2026, block_geoid=[""], state_name=["TX"]),
                _mk_yr(2027, block_geoid=[""], state_name=["NY"]),
            ]
        )
    )
    assert ms6b.calculate("state_code", 2026).tolist() == ["TX"]
    assert ms6b.calculate("state_code", 2027).tolist() == ["NY"]

    # 7a. Explicit False locality constraint zip_code="10470", in_nyc=False -> Westchester 361190015031011.
    ms7a = Microsimulation(dataset=_mk_yr(2026, zip_code=["10470"], in_nyc=[False]))
    assert ms7a.calculate("block_geoid", 2026).tolist() == ["361190015031011"]
    assert ms7a.calculate("in_nyc", 2026).tolist() == [False]

    # 7b. Adding conflicting short county "005" (Bronx) with zip_code="10470", in_nyc=False raises.
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026, zip_code=["10470"], in_nyc=[False], county_fips=["005"]
            )
        )


def test_us_round50_regressions():
    """Round 50 regressions #2, #3, #4, #5."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import Microsimulation

    # 2a/b. zcta='UNKNOWN' and ZIP+4 '02800-1234' do not bypass ZIP3 ambiguity with county_fips='005'.
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid(
            {"three_digit_zip_code": "028", "county_fips": "005", "zcta": "UNKNOWN"}
        )
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid({"zip_code": "02800-1234", "county_fips": "005"})

    def _mk_yr(yr: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [40.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=yr, person=person, **frames)

    # 3. 2025 Manhattan block -> 2026 state_code="NY", in_nyc=False moves cleanly to Albany 36001.
    ms3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610001001001"]),
                _mk_yr(2026, state_code=["NY"], in_nyc=[False]),
            ]
        )
    )
    assert ms3.calculate("county_fips", 2026).tolist() == ["36001"]
    assert ms3.calculate("in_nyc", 2026).tolist() == [False]

    # 4. Dallas block + stale in_nyc=True (2025) -> Oakland ZIP 94601 (2026, in_nyc omitted)
    # -> repeated in_nyc=True (2027) stays Oakland 06001.
    ms4 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], in_nyc=[True]),
                _mk_yr(2026, zip_code=["94601"]),
                _mk_yr(2027, in_nyc=[True]),
            ]
        )
    )
    assert ms4.calculate("county_fips", 2026).tolist() == ["06001"]
    assert ms4.calculate("county_fips", 2027).tolist() == ["06001"]

    # 5. CT planning-region county_fips ("130" and "09130") in datasets resolves legacy 09007.
    for ct_cf in ("130", "09130"):
        ms5 = Microsimulation(
            dataset=_mk_yr(2026, state_code=["CT"], county_fips=[ct_cf])
        )
        assert ms5.calculate("county_fips", 2026).tolist() == ["09007"]
        assert ms5.calculate("county", 2026).tolist() == ["MIDDLESEX_COUNTY_CT"]
        assert ms5.calculate("block_geoid", 2026).tolist()[0].startswith("09007")


def test_us_round51_regressions():
    """Round 51 regressions #1, #2, #3."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import Microsimulation

    def _mk_yr(yr: int, **hh_extra) -> USSingleYearDataset:
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": [1]}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0],
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": [1],
                "age": [40.0],
                **{f"person_{u}_id": [1] for u in units},
            }
        )
        return USSingleYearDataset(time_period=yr, person=person, **frames)

    # 1. Explicit Oakland block in 2026 preserves omitted stale in_nyc=True from 2025.
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], in_nyc=[True]),
                _mk_yr(2026, block_geoid=["060014061001002"]),
                _mk_yr(2027, in_nyc=[True]),
            ]
        )
    )
    assert ms1.calculate("county_fips", 2027).tolist() == ["06001"]

    # 2a. Interstate move from Manhattan to state_code="CA", in_ala=False -> Alpine 06003.
    ms2a = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610001001001"]),
                _mk_yr(2026, state_code=["CA"], in_ala=[False]),
            ]
        )
    )
    assert ms2a.calculate("county_fips", 2026).tolist() == ["06003"]
    assert ms2a.calculate("in_ala", 2026).tolist() == [False]

    # 2b. Single-year dataset with state_code="CA", in_ala=False -> Alpine 06003.
    ms2b = Microsimulation(dataset=_mk_yr(2026, state_code=["CA"], in_ala=[False]))
    assert ms2b.calculate("county_fips", 2026).tolist() == ["06003"]
    assert ms2b.calculate("in_ala", 2026).tolist() == [False]

    # 3. CT planning region 09130 + compatible legacy county MIDDLESEX_COUNTY_CT resolves 090075411001004.
    ms3 = Microsimulation(
        dataset=_mk_yr(
            2026,
            state_code=["CT"],
            county_fips=["09130"],
            county=["MIDDLESEX_COUNTY_CT"],
        )
    )
    assert ms3.calculate("block_geoid", 2026).tolist() == ["090075411001004"]
    assert ms3.calculate("county_fips", 2026).tolist() == ["09007"]


def test_us_round52_regressions():
    """Round 52 regressions #2-#7."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import Microsimulation

    def _mk_yr(yr: int, n: int = 1, **hh_extra) -> USSingleYearDataset:
        ids = list(range(1, n + 1))
        units = ("tax_unit", "family", "spm_unit", "marital_unit", "household")
        frames = {u: pd.DataFrame({f"{u}_id": ids}) for u in units}
        frames["household"] = frames["household"].assign(
            household_weight=[1.0] * n,
            **hh_extra,
        )
        person = pd.DataFrame(
            {
                "person_id": ids,
                "age": [40.0] * n,
                "employment_income": [100_000.0] * n,
                **{f"person_{u}_id": ids for u in units},
            }
        )
        return USSingleYearDataset(time_period=yr, person=person, **frames)

    # 2. Short CT planning region '130' qualified by county='MIDDLESEX_COUNTY_CT' (no state_code).
    ms2 = Microsimulation(
        dataset=_mk_yr(2026, county_fips=["130"], county=["MIDDLESEX_COUNTY_CT"])
    )
    assert ms2.calculate("block_geoid", 2026).tolist() == ["090075411001004"]

    # 3. Contradictory legacy counties MIDDLESEX + NEW_LONDON beside CT planning region 09130 raises.
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_yr(
                2026,
                county_fips=["09130"],
                county=["MIDDLESEX_COUNTY_CT"],
                county_str=["NEW_LONDON_COUNTY_CT"],
            )
        )

    # 4. Multi-year county move within CT planning region 09130 (MIDDLESEX -> NEW_LONDON) moves to 09011.
    ms4 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, county_fips=["09130"], county=["MIDDLESEX_COUNTY_CT"]),
                _mk_yr(2026, county_fips=["09130"], county=["NEW_LONDON_COUNTY_CT"]),
            ]
        )
    )
    assert ms4.calculate("block_geoid", 2026).tolist() == ["090116501001003"]
    assert ms4.calculate("county_fips", 2026).tolist() == ["09011"]

    # 5. Unanchored Manhattan (2025) -> state_code='NY', in_nyc=False (2026) resolves Albany 36001.
    ms5 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, state_code=["NY"], county_fips=["36061"]),
                _mk_yr(2026, state_code=["NY"], in_nyc=[False]),
            ]
        )
    )
    assert ms5.calculate("county_fips", 2026).tolist() == ["36001"]
    assert ms5.calculate("in_nyc", 2026).tolist() == [False]

    # 6. Replacing stale state_code='NY' (2025) with stale state_code='FL' (2026) retires 'NY',
    # so 2027 state_code='NY' moves to NY.
    ms6 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["481130005021008"], state_code=["NY"]),
                _mk_yr(2026, block_geoid=["060014061001002"], state_code=["FL"]),
                _mk_yr(2027, state_code=["NY"]),
            ]
        )
    )
    assert ms6.calculate("state_code", 2027).tolist() == ["NY"]

    # 7. Missing in_nyc=[None, False] on two Manhattan households keeps row 0 in Manhattan (NYC tax > 0)
    # and moves only row 1 to Albany 36001.
    ms7 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    n=2,
                    block_geoid=["360610001001001", "360610001001001"],
                ),
                _mk_yr(2026, n=2, in_nyc=[None, False]),
            ]
        )
    )
    assert ms7.calculate("county_fips", 2026).tolist() == ["36061", "36001"]
    assert ms7.calculate("in_nyc", 2026).tolist() == [True, False]
    nyc_tax = ms7.calculate("nyc_income_tax", 2026).tolist()
    assert nyc_tax[0] > 3_000.0
    assert nyc_tax[1] == 0.0


def test_us_round53_regressions():
    """Round 53 #1-#2: repeated stale CT county alias preserves block; unanchored null in_nyc derives True."""
    import pandas as pd
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_yr(year: int, n: int = 1, **hh_cols) -> USSingleYearDataset:
        ids = list(range(1, n + 1))
        return USSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [100_000.0] * n,
                    "person_household_id": ids,
                    "person_tax_unit_id": ids,
                    "person_family_id": ids,
                    "person_spm_unit_id": ids,
                    "person_marital_unit_id": ids,
                }
            ),
            household=pd.DataFrame(
                {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            family=pd.DataFrame({"family_id": ids}),
            spm_unit=pd.DataFrame({"spm_unit_id": ids}),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=year,
        )

    # 1. Repeating stale county_fips="09130" + county="NEW_LONDON_COUNTY_CT" beside
    # Manhattan block preserves Manhattan block and NYC income tax.
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["360610001001001"],
                    county_fips=["09130"],
                    county=["NEW_LONDON_COUNTY_CT"],
                ),
                _mk_yr(
                    2026,
                    county_fips=["09130"],
                    county=["NEW_LONDON_COUNTY_CT"],
                ),
            ]
        )
    )
    assert ms1.calculate("block_geoid", 2026).tolist() == ["360610001001001"]
    assert float(ms1.calculate("nyc_income_tax", 2026)[0]) > 3_000.0

    # 2. Single-year unanchored Manhattan dataset with in_nyc=[None] derives in_nyc=True and NYC tax > 0.
    ms2 = Microsimulation(
        dataset=_mk_yr(
            2026,
            state_code=["NY"],
            county_fips=["36061"],
            in_nyc=[None],
        )
    )
    assert ms2.calculate("in_nyc", 2026).tolist() == [True]
    assert float(ms2.calculate("nyc_income_tax", 2026)[0]) > 3_000.0


def test_us_round54_regressions():
    """Round 54 #1-#4: stale county alias alone, stale territory/mil ZIP repeat, fallback county flag repair, nullable pd.NA boolean flags."""
    import pandas as pd
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_yr(
        year: int, n: int = 1, income: float = 100_000.0, **hh_cols
    ) -> USSingleYearDataset:
        ids = list(range(1, n + 1))
        return USSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [income] * n,
                    "person_household_id": ids,
                    "person_tax_unit_id": ids,
                    "person_family_id": ids,
                    "person_spm_unit_id": ids,
                    "person_marital_unit_id": ids,
                }
            ),
            household=pd.DataFrame(
                {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            family=pd.DataFrame({"family_id": ids}),
            spm_unit=pd.DataFrame({"spm_unit_id": ids}),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=year,
        )

    # 1. Stale county alias repeating alone (without county_fips) preserves Manhattan block.
    ms1 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["360610001001001"],
                    county_fips=["09130"],
                    county=["NEW_LONDON_COUNTY_CT"],
                ),
                _mk_yr(2026, county=["NEW_LONDON_COUNTY_CT"]),
            ]
        )
    )
    assert ms1.calculate("block_geoid", 2026).tolist() == ["360610001001001"]
    assert float(ms1.calculate("nyc_income_tax", 2026)[0]) > 3_000.0

    # 2. Repeating stale territorial (96910) or military (09012) ZIP preserves Manhattan block.
    for z in ("96910", "09012"):
        ms2 = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_yr(2025, block_geoid=["360610001001001"], zip_code=[z]),
                    _mk_yr(2026, zip_code=[z]),
                ]
            )
        )
        assert ms2.calculate("block_geoid", 2026).tolist() == ["360610001001001"]
        assert float(ms2.calculate("nyc_income_tax", 2026)[0]) > 3_000.0

    # 3. Partial-null county flag in_ala=[None, False] with state_fips=[6, 48] derives in_ala=True for CA (Alameda 06001).
    ms3 = Microsimulation(
        dataset=_mk_yr(
            2026,
            n=2,
            income=0.0,
            state_fips=[6, 48],
            in_ala=[None, False],
        )
    )
    assert ms3.calculate("county_fips", 2026).tolist()[0] == "06001"
    assert ms3.calculate("in_ala", 2026).tolist() == [True, False]

    # 4. Nullable pandas boolean Series with pd.NA loads cleanly in both single-year and multi-year loaders.
    ds4_single = _mk_yr(
        2026,
        n=2,
        state_code=["NY", "NY"],
        county_fips=["36061", "36061"],
        in_nyc=pd.Series([pd.NA, True], dtype="boolean"),
    )
    ms4_s = Microsimulation(dataset=ds4_single)
    assert ms4_s.calculate("in_nyc", 2026).tolist() == [True, True]
    ms4_m = Microsimulation(dataset=USMultiYearDataset(datasets=[ds4_single]))
    assert ms4_m.calculate("in_nyc", 2026).tolist() == [True, True]


def test_us_round55_regressions():
    """Round 55 #1-#2: repeated stale territorial/mil ZIP beside state_code='NY'; mixed nullable in_la derives LA County not Louisiana."""
    import pandas as pd
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_yr(
        year: int, n: int = 1, income: float = 100_000.0, **hh_cols
    ) -> USSingleYearDataset:
        ids = list(range(1, n + 1))
        return USSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35.0] * n,
                    "employment_income": [income] * n,
                    "person_household_id": ids,
                    "person_tax_unit_id": ids,
                    "person_family_id": ids,
                    "person_spm_unit_id": ids,
                    "person_marital_unit_id": ids,
                }
            ),
            household=pd.DataFrame(
                {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            family=pd.DataFrame({"family_id": ids}),
            spm_unit=pd.DataFrame({"spm_unit_id": ids}),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=year,
        )

    # 1. Repeating stale territorial (96910) or military (09012) ZIP alongside state_code="NY"
    # (even with a compatible tract_geoid="36061000100") carries Manhattan block 360610001001001.
    for z in ("96910", "09012"):
        ms1 = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_yr(
                        2025,
                        block_geoid=["360610001001001"],
                        state_code=["NY"],
                        zip_code=[z],
                    ),
                    _mk_yr(
                        2026,
                        state_code=["NY"],
                        zip_code=[z],
                        tract_geoid=["36061000100"],
                    ),
                ]
            )
        )
        assert ms1.calculate("block_geoid", 2026).tolist() == ["360610001001001"]
        assert float(ms1.calculate("nyc_income_tax", 2026)[0]) > 3_000.0

    # 2. Mixed nullable in_la=[pd.NA, False] for Los Angeles County (06037) vs Orleans Parish LA (22071)
    # derives in_la=[True, False] (county flag wins over Louisiana state code) and pays CA LA EZ-SAVE.
    ds2 = _mk_yr(
        2026,
        n=2,
        income=0.0,
        state_fips=[6, 22],
        county_fips=["06037", "22071"],
        tenant_pays_utilities=[True, True],
        in_la=pd.Series([pd.NA, False], dtype="boolean"),
    )
    ds2.person["pre_subsidy_electricity_expense"] = [1_200.0, 1_200.0]
    for loaded in (ds2, USMultiYearDataset(datasets=[ds2])):
        ms2 = Microsimulation(dataset=loaded)
        assert ms2.calculate("in_la", 2026).tolist() == [True, False]
        ez = ms2.calculate("ca_la_ez_save", "2026-01").tolist()
        assert ez[0] > 0.0
        assert ez[1] == 0.0


def test_us_round57_regressions():
    """Round 57 US regressions: CT historical town FMR, text bool flags, stale postal move, nullable state_fips."""
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_yr(year, n=1, income=100_000.0, **hh_cols):
        ids = list(range(1, n + 1))
        return USSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "age": [35] * n,
                    "employment_income": [income] * n,
                    "person_household_id": ids,
                    "person_tax_unit_id": ids,
                    "person_family_id": ids,
                    "person_spm_unit_id": ids,
                    "person_marital_unit_id": ids,
                }
            ),
            household=pd.DataFrame(
                {"household_id": ids, "household_weight": [1.0] * n, **hh_cols}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            family=pd.DataFrame({"family_id": ids}),
            spm_unit=pd.DataFrame({"spm_unit_id": ids}),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=year,
        )

    # P0 #1: FY2025 CT Oxford town FMR uses exact town 0900958300 ($3,182*12 = $38,184) before county median.
    sim_ct = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 35}}},
            "households": {
                "hh": {
                    "members": ["adult"],
                    "block_geoid": {"2025": "090093461011001"},
                    "bedrooms": {"2025": 4},
                }
            },
        }
    )
    assert float(sim_ct.calculate("hud_fair_market_rent", 2025)[0]) == pytest.approx(
        38_184.0
    )

    # P0 #2: Dataset text flag in_yonkers="False" parses as False (no Yonkers income tax).
    ds_yonk = _mk_yr(
        2026,
        income=100_000.0,
        county_fips=["36119"],
        in_yonkers=["False"],
    )
    ms_yonk = Microsimulation(dataset=USMultiYearDataset(datasets=[ds_yonk]))
    assert bool(ms_yonk.calculate("in_yonkers", 2026).values[0]) is False
    assert float(ms_yonk.calculate("ny_yonkers_income_tax", 2026).values[0]) == 0.0

    # P1 #1: Repeating stale territorial ZIP 96910 alongside a genuine 2026 tract move
    # resolves to the new Manhattan tract without reintroducing Guam.
    ms_tract_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["360610001001001"],
                    state_code=["NY"],
                    zip_code=["96910"],
                ),
                _mk_yr(
                    2026,
                    state_code=["NY"],
                    zip_code=["96910"],
                    tract_geoid=["36061005800"],
                ),
            ]
        )
    )
    assert (
        ms_tract_move.calculate("block_geoid", 2026)
        .tolist()[0]
        .startswith("36061005800")
    )
    assert ms_tract_move.calculate("state_code", 2026).tolist() == ["NY"]

    # P1 #2: Nullable Int64 state_fips=[pd.NA, 48] loads cleanly and reconciles from blocks.
    ds_na_sf = _mk_yr(
        2026,
        n=2,
        block_geoid=["360610001001001", "481130005021008"],
        state_fips=pd.Series([pd.NA, 48], dtype="Int64"),
    )
    ms_na_sf = Microsimulation(dataset=USMultiYearDataset(datasets=[ds_na_sf]))
    assert ms_na_sf.calculate("state_fips", 2026).tolist() == [36, 48]

    # Round 58 P0 #1: Post-init partial flag edit [None, True] preserves untouched Manhattan row.
    sim_flag_partial = Simulation(
        situation={
            "people": {
                "p0": {"age": {2026: 35}, "employment_income": {2026: 100_000}},
                "p1": {"age": {2026: 35}, "employment_income": {2026: 100_000}},
            },
            "households": {
                "h0": {"members": ["p0"], "county_fips": {2026: "36061"}},
                "h1": {"members": ["p1"], "county_fips": {2026: "36059"}},
            },
            "tax_units": {"t0": {"members": ["p0"]}, "t1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "spm_units": {"s0": {"members": ["p0"]}, "s1": {"members": ["p1"]}},
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
        }
    )
    nyc_before = float(sim_flag_partial.calculate("nyc_income_tax", 2026)[0])
    assert nyc_before > 3_000.0
    sim_flag_partial.set_input("in_nyc", 2026, [None, True])
    assert sim_flag_partial.calculate("county_fips", 2026).tolist()[0] == "36061"
    assert float(
        sim_flag_partial.calculate("nyc_income_tax", 2026)[0]
    ) == pytest.approx(nyc_before)

    # Round 58 P0 #2: Simulation(dataset=...) also handles nullable Int64 state_fips=[pd.NA, 48].
    sim_na_sf = Simulation(dataset=USMultiYearDataset(datasets=[ds_na_sf]))
    assert sim_na_sf.calculate("state_fips", 2026).tolist() == [36, 48]

    # Round 58 P0 #3: Repeated stale Houston ZIP 77002 does not poison Illinois move FMR/housing assistance,
    # repeated stale 06001 does not reject a Guam move, and short county 019 resolves to AZ 04019.
    def _mk_renter_yr(year, **hh_cols):
        ds_r = _mk_yr(year, income=12_000.0, bedrooms=[2], **hh_cols)
        ds_r.person["pre_subsidy_rent"] = [22_000.0]
        ds_r.spm_unit["spm_unit_tenure_type"] = ["RENTER"]
        ds_r.spm_unit["takes_up_housing_assistance_if_eligible"] = [True]
        return ds_r

    ms_il_stale = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_renter_yr(
                    2025, block_geoid=["360610001001001"], zip_code=["77002"]
                ),
                _mk_renter_yr(2026, state_code=["IL"], zip_code=["77002"]),
            ]
        )
    )
    ms_il_clean = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_renter_yr(
                    2025, block_geoid=["360610001001001"], zip_code=["77002"]
                ),
                _mk_renter_yr(2026, state_code=["IL"]),
            ]
        )
    )
    assert float(
        ms_il_stale.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(
        float(ms_il_clean.calculate("housing_assistance", 2026).values[0]), abs=1.0
    )

    ms_gu_stale = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610001001001"], zip_code=["06001"]),
                _mk_yr(2026, state_code=["GU"], zip_code=["06001"]),
            ]
        )
    )
    assert ms_gu_stale.calculate("state_code", 2026).tolist() == ["GU"]

    ms_az_short = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(2025, block_geoid=["360610001001001"], zip_code=["77002"]),
                _mk_yr(
                    2026,
                    tract_geoid=["04019000100"],
                    county_fips=["019"],
                    zip_code=["77002"],
                ),
            ]
        )
    )
    assert ms_az_short.calculate("county_fips", 2026).tolist() == ["04019"]

    # Round 58 P1 #1: Fractional US geography axes (min=10, max=11, count=3 and bound 10.5) raise.
    for ax_spec in (
        {"name": "state_code", "min": 10, "max": 11, "count": 3, "period": 2026},
        {"name": "state_code", "min": 10.5, "max": 11, "count": 2, "period": 2026},
        {"name": "state_fips", "min": 36, "max": 37, "count": 3, "period": 2026},
    ):
        with pytest.raises(GeographyConflictError):
            Simulation(
                situation={
                    "people": {"p": {"age": {2026: 35}}},
                    "households": {"h": {"members": ["p"]}},
                    "axes": [[ax_spec]],
                }
            )


def test_us_round59_regressions():
    import numpy as np
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    def _mk_yr(year, *, ids=None, income=100_000.0, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids_arr = list(ids) if ids is not None else list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {"household_id": ids_arr, "household_weight": [1.0] * n, **hh_cols}
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids_arr}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids_arr,
                "age": [35.0] * n,
                "employment_income": [income] * n,
                **{f"person_{u}_id": ids_arr for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # Round 59 P0 #1: Partial flag edit [None, True] preserves unanchored county-only row 0
    # without inventing a Yonkers block or Yonkers income tax.
    ds_west = _mk_yr(2026, county_fips=["36119", "36059"])
    sim_west = Simulation(dataset=USMultiYearDataset(datasets=[ds_west]))
    assert sim_west.calculate("block_geoid", 2026).tolist()[0] == ""
    assert float(sim_west.calculate("ny_yonkers_income_tax", 2026)[0]) == pytest.approx(
        0.0
    )
    sim_west.set_input("in_nyc", 2026, [None, True])
    assert sim_west.calculate("block_geoid", 2026).tolist()[0] == ""
    assert bool(sim_west.calculate("in_yonkers", 2026)[0]) is False
    assert float(sim_west.calculate("ny_yonkers_income_tax", 2026)[0]) == pytest.approx(
        0.0
    )

    # Round 59 P0 #2: Stale ZIP 77002 rejected in 2025/2026 stays suppressed in 2027
    # even after the 2026 Illinois move cleared the 2025 block anchor.
    ms_3yr_stale = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    bedrooms=[2],
                    block_geoid=["360610001001001"],
                    zip_code=["77002"],
                ),
                _mk_yr(2026, bedrooms=[2], state_code=["IL"], zip_code=["77002"]),
                _mk_yr(2027, bedrooms=[2], zip_code=["77002"]),
            ]
        )
    )
    ms_3yr_clean = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    bedrooms=[2],
                    block_geoid=["360610001001001"],
                    zip_code=["77002"],
                ),
                _mk_yr(2026, bedrooms=[2], state_code=["IL"]),
                _mk_yr(2027, bedrooms=[2]),
            ]
        )
    )
    assert ms_3yr_stale.calculate("state_code", 2027).tolist() == ["IL"]
    assert float(
        ms_3yr_stale.calculate("small_area_fair_market_rent", 2027).values[0]
    ) == pytest.approx(
        float(ms_3yr_clean.calculate("small_area_fair_market_rent", 2027).values[0]),
        abs=1.0,
    )

    # Round 59 P0 #3: Scoping preserves native state_name (7 = DC, FIPS 11) and county_str.
    out_dc = reconcile_us_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1], "state_name": [7]}),
        2026,
        requested_cols={"state_fips", "state_code"},
    )
    assert int(out_dc["state_fips"].iloc[0]) == 11
    assert str(out_dc["state_code"].iloc[0]) == "DC"

    out_cstr = reconcile_us_household_frame_for_scoping(
        pd.DataFrame({"household_id": [1], "county_str": ["New York County, NY"]}),
        2026,
        requested_cols={"county_fips", "state_fips"},
    )
    assert str(out_cstr["county_fips"].iloc[0]) == "36061"
    assert int(out_cstr["state_fips"].iloc[0]) == 36

    # Round 59 P0 #4: Multi-year scoping aligns frames by household_id when rows reorder.
    hh_2025 = pd.DataFrame({"household_id": [1, 2], "state_fips": [36, 6]})
    hh_2026 = pd.DataFrame({"household_id": [2, 1], "state_fips": [36, 6]})
    out_2025 = reconcile_us_household_frame_for_scoping(
        hh_2025,
        2025,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_2025, 2026: hh_2026},
    )
    out_2026 = reconcile_us_household_frame_for_scoping(
        hh_2026,
        2026,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_2025, 2026: hh_2026},
    )
    assert out_2025["state_fips"].tolist() == [36, 6]
    assert out_2026["state_fips"].tolist() == [36, 6]

    # Also verify partial-ID multi-year alignment with state_code (enum without UNKNOWN)
    hh_obs = pd.DataFrame({"household_id": [1], "state_code": ["NY"]})
    hh_tgt = pd.DataFrame({"household_id": [1, 2], "state_fips": [0, 6]})
    out_partial = reconcile_us_household_frame_for_scoping(
        hh_tgt,
        2026,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_obs, 2026: hh_tgt},
    )
    assert out_partial["state_fips"].tolist() == [36, 6]


def test_us_round60_regressions():
    import pandas as pd

    from policyengine_us import Microsimulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    def _mk_yr(year, *, ids=None, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids_arr = list(ids) if ids is not None else list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {"household_id": ids_arr, "household_weight": [1.0] * n, **hh_cols}
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids_arr}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids_arr,
                "age": [35.0] * n,
                "employment_income": [50_000.0] * n,
                **{f"person_{u}_id": ids_arr for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # Round 60 P1 #1: Previously stale ZIP 77002 is accepted when household explicitly moves to TX in 2027.
    ms_tx_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    bedrooms=[2],
                    block_geoid=["360610001001001"],
                    zip_code=["77002"],
                ),
                _mk_yr(2026, bedrooms=[2], state_code=["IL"], zip_code=["77002"]),
                _mk_yr(2027, bedrooms=[2], state_code=["TX"], zip_code=["77002"]),
            ]
        )
    )
    assert ms_tx_move.calculate("county_fips", 2027).tolist() == ["48201"]
    assert ms_tx_move.calculate("zip_code", 2027).tolist() == ["77002"]
    assert float(
        ms_tx_move.calculate("hud_fair_market_rent", 2027).values[0]
    ) == pytest.approx(18_876.0, abs=10.0)

    # Round 60 P1 #2: Partial locality edit [None, True] preserves untouched military ZIP 09012 / ZIP3 090.
    ms_mil = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2026,
                    state_code_str=["AE", "NY"],
                    zip_code=["09012", ""],
                    county_fips=["", "36059"],
                )
            ]
        )
    )
    ms_mil.set_input("in_nyc", 2026, [None, True])
    assert ms_mil.calculate("state_code_str", 2026).tolist()[0] == "AE"
    assert ms_mil.calculate("zip_code", 2026).tolist()[0] == "09012"
    assert ms_mil.calculate("three_digit_zip_code", 2026).tolist()[0] == "090"

    # Round 60 P1 #3: Column order [household_id, state_name=7, state_code_str=""] preserves DC (FIPS 11).
    hh_2025 = pd.DataFrame(
        {"household_id": [1], "state_name": [7], "state_code_str": [""]}
    )
    hh_2026 = pd.DataFrame({"household_id": [1, 2], "state_fips": [0, 6]})
    out_dc_2026 = reconcile_us_household_frame_for_scoping(
        hh_2026,
        2026,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_2025, 2026: hh_2026},
    )
    assert out_dc_2026["state_fips"].tolist() == [11, 6]

    # Round 60 P1 #4: Integral float county_fips=[18097.0, 18089.0] canonicalizes to 5-digit strings in scoping.
    hh_float_cf = pd.DataFrame(
        {
            "household_id": [1, 2],
            "state_fips": [18, 18],
            "county_fips": [18097.0, 18089.0],
        }
    )
    out_cf = reconcile_us_household_frame_for_scoping(
        hh_float_cf, 2026, requested_cols={"county_fips"}
    )
    assert out_cf["county_fips"].tolist() == ["18097", "18089"]


def test_us_round61_regressions():
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    def _mk_yr(year, *, ids=None, income=50_000.0, **hh_cols):
        n = len(next(iter(hh_cols.values())))
        ids_arr = list(ids) if ids is not None else list(range(1, n + 1))
        units = ["household", "family", "tax_unit", "spm_unit", "marital_unit"]
        hh_df = pd.DataFrame(
            {"household_id": ids_arr, "household_weight": [1.0] * n, **hh_cols}
        )
        frames = {
            u: (hh_df if u == "household" else pd.DataFrame({f"{u}_id": ids_arr}))
            for u in units
        }
        person = pd.DataFrame(
            {
                "person_id": ids_arr,
                "age": [35.0] * n,
                "employment_income": [income] * n,
                **{f"person_{u}_id": ids_arr for u in units},
            }
        )
        return USSingleYearDataset(time_period=year, person=person, **frames)

    # Round 61 P1 #1: Repeated ZIP 75201 with short-county "113" in 2027 moves to Dallas County TX (48113).
    ms_short = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    bedrooms=[2],
                    block_geoid=["360610001001001"],
                    zip_code=["75201"],
                ),
                _mk_yr(2026, bedrooms=[2], state_code=["IL"], zip_code=["75201"]),
                _mk_yr(2027, bedrooms=[2], county_fips=["113"], zip_code=["75201"]),
            ]
        )
    )
    assert ms_short.calculate("county_fips", 2027).tolist() == ["48113"]
    assert float(
        ms_short.calculate("hud_fair_market_rent", 2027).values[0]
    ) == pytest.approx(23_172.0, abs=10.0)

    # Round 61 P1 #2: Partial edit preserves military ZIP+4 ("09012-1234"), float ZIP5 (9012.0), float ZIP3 (90.0).
    for kw, exp_zip, exp_zip3 in (
        ({"zip_code": ["09012-1234", None]}, "09012", "090"),
        ({"zip_code": [9012.0, None]}, "09012", "090"),
        ({"three_digit_zip_code": [90.0, None]}, "", "090"),
    ):
        ms_mil_fmt = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    _mk_yr(
                        2026,
                        state_code_str=["AE", "NY"],
                        county_fips=["", "36059"],
                        **kw,
                    )
                ]
            )
        )
        ms_mil_fmt.set_input("in_nyc", 2026, [None, True])
        if exp_zip:
            assert ms_mil_fmt.calculate("zip_code", 2026).tolist()[0] == exp_zip
        assert (
            ms_mil_fmt.calculate("three_digit_zip_code", 2026).tolist()[0] == exp_zip3
        )

    # Round 61 P1 #3: Nullable float county_fips=[18097.0, None] canonicalizes to ["18097", ""].
    out_null_cf = reconcile_us_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1, 2],
                "state_fips": [18, 18],
                "county_fips": [18097.0, None],
            }
        ),
        2026,
        requested_cols={"county_fips"},
    )
    assert out_null_cf["county_fips"].tolist() == ["18097", ""]

    # Round 61 P1 #4: Unmatched target ID does not break carried authoritative block over stale state_code_str.
    hh_2025_blk = pd.DataFrame(
        {
            "household_id": [1],
            "block_geoid": ["360610001001001"],
            "state_name": ["NY"],
            "state_code_str": ["CA"],
        }
    )
    hh_2026_blk = pd.DataFrame({"household_id": [1, 2], "state_fips": [0, 48]})
    out_blk = reconcile_us_household_frame_for_scoping(
        hh_2026_blk,
        2026,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_2025_blk, 2026: hh_2026_blk},
    )
    assert out_blk["state_fips"].tolist() == [36, 48]

    # Round 61 P1 #5: Kings County county_fips="36047", county_fips=36047.0, and county_str="KINGS_COUNTY_NY"
    # all compute identical local_sales_tax ($502.12).
    lst_vals = []
    for kw in (
        {"county_fips": ["36047"]},
        {"county_fips": [36047.0]},
        {"state_code": ["NY"], "county_str": ["KINGS_COUNTY_NY"]},
    ):
        ms_k = Microsimulation(
            dataset=USMultiYearDataset(datasets=[_mk_yr(2025, **kw)])
        )
        lst_vals.append(float(ms_k.calculate("local_sales_tax", 2025).values[0]))
    assert lst_vals[1] == pytest.approx(lst_vals[0], abs=0.05)
    assert lst_vals[2] == pytest.approx(lst_vals[0], abs=0.05)

    # Round 61 P1 #6: Coarse county_fips="09001" uses Fairfield County FMR ($26,844 FY25, $16,524 FY17).
    for yr, exp_fmr in ((2025, 26_844.0), (2017, 16_524.0)):
        sim_ct = Simulation(
            situation={
                "people": {"p": {"age": {yr: 35}}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "county_fips": {yr: "09001"},
                        "bedrooms": {yr: 2},
                    }
                },
            }
        )
        assert float(sim_ct.calculate("hud_fair_market_rent", yr)[0]) == pytest.approx(
            exp_fmr, abs=1.0
        )

    # Round 61 P1 #7: CT block 090035001001000 in 2015/2016 falls back to FY2017 Hartford County ($89,700 AMI / $47,600 LIL).
    from policyengine_us.parameters.gov.hud.income_limits import (
        lookup_income_limit,
        lookup_sized_income_limit,
    )

    for yr in (2015, 2016):
        ami = lookup_income_limit(["09003"], yr, "ami", block_geoid=["090035001001000"])
        lil = lookup_sized_income_limit(
            ["09003"], [1], yr, "low_income", block_geoid=["090035001001000"]
        )
        assert float(ami[0]) == pytest.approx(89_700.0, abs=1.0)
        assert float(lil[0]) == pytest.approx(47_600.0, abs=1.0)

    # Round 62 P1 #1: Coarse 2024 county_fips="09001" followed by exact 2025 Greenwich block gets $31,320 FMR.
    sim_ct_refine = Simulation(
        situation={
            "people": {"p": {"age": {2024: 35, 2025: 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "county_fips": {2024: "09001"},
                    "block_geoid": {2025: "090010101011000"},
                    "bedrooms": {2025: 2},
                }
            },
        }
    )
    assert float(
        sim_ct_refine.calculate("hud_fair_market_rent", 2025)[0]
    ) == pytest.approx(31_320.0, abs=1.0)

    # Round 62 P1 #2: Integer block_geoid=360610001001001 survives multi-year reindexing over stale state_code_str.
    hh_2025_int_blk = pd.DataFrame(
        {
            "household_id": [1],
            "block_geoid": [360610001001001],
            "state_name": ["NY"],
            "state_code_str": ["CA"],
        }
    )
    out_int_blk = reconcile_us_household_frame_for_scoping(
        hh_2026_blk,
        2026,
        requested_cols={"state_fips"},
        multi_year_hh={2025: hh_2025_int_blk, 2026: hh_2026_blk},
    )
    assert out_int_blk["state_fips"].tolist() == [36, 48]

    # Round 62 P1 #3: District-only 2027 move (CD 3603 + repeated ZIP 11362) activates Queens ZIP 11362 + NYC tax.
    ms_cd_move = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    income=100_000.0,
                    block_geoid=["060371011101000"],
                    zip_code=["11362"],
                ),
                _mk_yr(2026, income=100_000.0, state_code=["IL"], zip_code=["11362"]),
                _mk_yr(
                    2027,
                    income=100_000.0,
                    congressional_district_geoid=[3603],
                    zip_code=["11362"],
                ),
            ]
        )
    )
    assert ms_cd_move.calculate("zip_code", 2027).tolist() == ["11362"]
    assert float(ms_cd_move.calculate("nyc_income_tax", 2027).values[0]) > 3_000.0


def test_us_round63_regressions():
    """Round 63 P0 #1 and P1 #1-#4 US regressions."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    # Round 63 P0 #1: Partial block_geoid set_input preserves untouched household's inherited 2024 coarse status.
    sim_partial = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2025: 35},
                    "employment_income": {2025: 10_000},
                    "pre_subsidy_rent": {2025: 40_000},
                },
                "p2": {
                    "age": {2025: 35},
                    "employment_income": {2025: 10_000},
                    "pre_subsidy_rent": {2025: 40_000},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "county_fips": {2024: "09001"},
                    "bedrooms": {2025: 2},
                },
                "h2": {
                    "members": ["p2"],
                    "county_fips": {2024: "09001"},
                    "bedrooms": {2025: 2},
                },
            },
            "spm_units": {
                "s1": {
                    "members": ["p1"],
                    "spm_unit_tenure_type": {2025: "RENTER"},
                },
                "s2": {
                    "members": ["p2"],
                    "spm_unit_tenure_type": {2025: "RENTER"},
                },
            },
        }
    )
    sim_partial.set_input("block_geoid", 2025, ["090010101011000", None])
    ha_partial = sim_partial.calculate("housing_assistance", 2025)
    assert float(ha_partial[0]) == pytest.approx(28_320.0, abs=1.0)
    assert float(ha_partial[1]) == pytest.approx(23_844.0, abs=1.0)

    # Round 63 P1 #1: Mutually incompatible repeated stale postal fields (ZIP 11362 + ZCTA 11363) are discarded on CD 3603 move.
    def _mk_yr(yr, **hh_extra):
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [100_000.0],
                }
            ),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], **hh_extra}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    ms_stale_pair = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_yr(
                    2025,
                    block_geoid=["060371011101000"],
                    zip_code=["11362"],
                    zcta=["11363"],
                ),
                _mk_yr(2026, state_code=["IL"], zip_code=["11362"], zcta=["11363"]),
                _mk_yr(
                    2027,
                    congressional_district_geoid=[3603],
                    zip_code=["11362"],
                    zcta=["11363"],
                ),
            ]
        )
    )
    assert (
        int(ms_stale_pair.calculate("congressional_district_geoid", 2027).values[0])
        == 3603
    )

    # Round 63 P1 #2: Numeric block_geoid with leading zero (int and float) succeeds in multiyear scoping.
    hh_2026_ct = pd.DataFrame({"household_id": [1, 2], "state_fips": [0, 48]})
    for raw_bg_val in (90010101011000, 90010101011000.0):
        hh_2025_ct = pd.DataFrame(
            {
                "household_id": [1],
                "block_geoid": [raw_bg_val],
                "state_name": ["CT"],
                "state_code_str": ["CA"],
            }
        )
        out_ct = reconcile_us_household_frame_for_scoping(
            hh_2026_ct,
            2026,
            requested_cols={"state_fips"},
            multi_year_hh={2025: hh_2025_ct, 2026: hh_2026_ct},
        )
        assert out_ct["state_fips"].tolist() == [9, 48]

    # Round 63 P1 #3: Complete float enum column (no NaNs) succeeds in US scoping.
    out_flt_enum = reconcile_us_household_frame_for_scoping(
        pd.DataFrame(
            {
                "household_id": [1],
                "block_geoid": ["360610001001001"],
                "state_name": [32.0],
            }
        ),
        2026,
        requested_cols={"state_name"},
    )
    assert out_flt_enum["state_name"].tolist() == [32]

    # Round 63 P1 #4: County-only CT 09001 agrees across situation and native dataset in 2026 (FMR & income limits).
    for inc in (10_000.0, 78_000.0):
        sim_sit = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {2026: 35},
                        "employment_income": {2026: inc},
                        "pre_subsidy_rent": {2026: 40_000},
                    },
                },
                "households": {
                    "h": {
                        "members": ["p"],
                        "county_fips": {2026: "09001"},
                        "bedrooms": {2026: 2},
                    }
                },
                "spm_units": {
                    "s": {
                        "members": ["p"],
                        "spm_unit_tenure_type": {2026: "RENTER"},
                    }
                },
            }
        )
        ds_ct = USSingleYearDataset(
            time_period=2026,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [inc],
                    "pre_subsidy_rent": [40_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "county_fips": ["09001"],
                    "bedrooms": [2],
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame(
                {"spm_unit_id": [1], "spm_unit_tenure_type": ["RENTER"]}
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )
        sim_ds = Microsimulation(dataset=ds_ct)
        assert float(
            sim_sit.calculate("hud_fair_market_rent", 2026)[0]
        ) == pytest.approx(
            float(sim_ds.calculate("hud_fair_market_rent", 2026).values[0]), abs=1.0
        )
        assert float(sim_sit.calculate("housing_assistance", 2026)[0]) == pytest.approx(
            float(sim_ds.calculate("housing_assistance", 2026).values[0]), abs=1.0
        )
        assert bool(
            sim_sit.calculate("is_eligible_for_housing_assistance", 2026)[0]
        ) == bool(
            sim_ds.calculate("is_eligible_for_housing_assistance", 2026).values[0]
        )


def test_us_round64_regressions():
    """Round 64 P0 #1-#6 and P1 #7-#9 US regressions."""
    import pandas as pd
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    # Round 64 P0 #1: Adding another household's 2026 geography preserves household 1's carried 2025 ZIP 66036.
    sim_ks = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 35},
                    "employment_income": {2026: 10_000},
                    "pre_subsidy_rent": {2026: 40_000},
                },
                "p2": {
                    "age": {2026: 35},
                    "employment_income": {2026: 10_000},
                    "pre_subsidy_rent": {2026: 40_000},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "zip_code": {2025: "66036"},
                    "bedrooms": {2026: 2},
                },
                "h2": {
                    "members": ["p2"],
                    "zip_code": {2026: "66036"},
                    "bedrooms": {2026: 2},
                },
            },
            "spm_units": {
                "s1": {"members": ["p1"], "spm_unit_tenure_type": {2026: "RENTER"}},
                "s2": {"members": ["p2"], "spm_unit_tenure_type": {2026: "RENTER"}},
            },
        }
    )
    assert sim_ks.calculate("zip_code", 2026).tolist() == ["66036", "66036"]
    assert float(sim_ks.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        12_120.0, abs=1.0
    )

    # Round 64 P0 #2: Fine-block set_input in 2025 clears stale 2026 coarse marker when carried forward.
    sim_fwd = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 35},
                    "employment_income": {2026: 10_000},
                    "pre_subsidy_rent": {2026: 40_000},
                },
                "p2": {
                    "age": {2026: 35},
                    "employment_income": {2026: 10_000},
                    "pre_subsidy_rent": {2026: 40_000},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "county_fips": {2025: "09001"},
                    "bedrooms": {2026: 2},
                },
                "h2": {
                    "members": ["p2"],
                    "county_fips": {2026: "09001"},
                    "bedrooms": {2026: 2},
                },
            },
            "spm_units": {
                "s1": {"members": ["p1"], "spm_unit_tenure_type": {2026: "RENTER"}},
                "s2": {"members": ["p2"], "spm_unit_tenure_type": {2026: "RENTER"}},
            },
        }
    )
    sim_fwd.set_input("block_geoid", 2025, ["090010101011000", None])
    ha_fwd = sim_fwd.calculate("housing_assistance", 2026)
    assert float(ha_fwd[0]) == pytest.approx(27_132.0, abs=1.0)
    assert float(ha_fwd[1]) == pytest.approx(23_844.0, abs=1.0)

    # Round 64 P0 #3: Native dataset with numeric block_geoid 90010101011000 writes back padded CT block.
    def _mk_single(yr, **hh_extra):
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [10_000.0],
                    "pre_subsidy_rent": [40_000.0],
                }
            ),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], **hh_extra}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame(
                {"spm_unit_id": [1], "spm_unit_tenure_type": ["RENTER"]}
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    for raw_bg in (90010101011000, 90010101011000.0):
        ms_pad = Microsimulation(dataset=_mk_single(2026, block_geoid=[raw_bg]))
        assert ms_pad.calculate("block_geoid", 2026).tolist() == ["090010101011000"]
        assert int(ms_pad.calculate("state_fips", 2026).values[0]) == 9
        assert ms_pad.calculate("county_fips", 2026).tolist() == ["09001"]

    # Round 64 P0 #4: Reapplying compatible state_code="CT" or county_fips="09001" keeps fine block assistance.
    for var_re, val_re in (("state_code", ["CT"]), ("county_fips", ["09001"])):
        sim_re = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {2026: 35},
                        "employment_income": {2026: 10_000},
                        "pre_subsidy_rent": {2026: 40_000},
                    }
                },
                "households": {
                    "h": {
                        "members": ["p"],
                        "block_geoid": {2026: "090010101011000"},
                        "bedrooms": {2026: 2},
                    }
                },
                "spm_units": {
                    "s": {"members": ["p"], "spm_unit_tenure_type": {2026: "RENTER"}}
                },
            }
        )
        sim_re.set_input(var_re, 2026, val_re)
        assert float(sim_re.calculate("housing_assistance", 2026)[0]) == pytest.approx(
            27_132.0, abs=1.0
        )

    # Round 64 P0 #5: subsample(1) remaps _coarse_geo_slots by household_id instead of inheriting discarded row 0.
    ds_sub = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_family_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [35, 35],
                "employment_income": [10_000.0, 10_000.0],
                "pre_subsidy_rent": [40_000.0, 40_000.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [0.0, 1.0],
                "county_fips": ["09001", ""],
                "block_geoid": ["", "090010101011000"],
                "bedrooms": [2, 2],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        spm_unit=pd.DataFrame(
            {"spm_unit_id": [1, 2], "spm_unit_tenure_type": ["RENTER", "RENTER"]}
        ),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
    )
    ms_sub = Microsimulation(dataset=ds_sub)
    ms_sub.subsample(1)
    assert float(
        ms_sub.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(27_132.0, abs=1.0)

    # Round 64 P0 #6: Axis on household 1 preserves coarse county_fips="09001" status on household 0.
    sim_ax = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 35},
                    "employment_income": {2026: 10_000},
                    "pre_subsidy_rent": {2026: 40_000},
                },
                "p2": {"age": {2026: 35}, "employment_income": {2026: 10_000}},
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "county_fips": {2026: "09001"},
                    "bedrooms": {2026: 2},
                },
                "h2": {"members": ["p2"]},
            },
            "spm_units": {
                "s1": {"members": ["p1"], "spm_unit_tenure_type": {2026: "RENTER"}},
                "s2": {"members": ["p2"], "spm_unit_tenure_type": {2026: "RENTER"}},
            },
            "axes": [
                [
                    {
                        "name": "state_fips",
                        "min": 9,
                        "max": 10,
                        "count": 2,
                        "period": 2026,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    ha_ax = sim_ax.calculate("housing_assistance", 2026)
    assert float(ha_ax[0]) == pytest.approx(23_844.0, abs=1.0)
    assert float(ha_ax[2]) == pytest.approx(23_844.0, abs=1.0)

    # Round 64 P1 #7: Stale ZIP3 099 is discarded when moving to AE with fresh ZIP 09012.
    ms_mil_z3 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_single(
                    2025,
                    block_geoid=["060371011101000"],
                    three_digit_zip_code=["099"],
                ),
                _mk_single(2026, state_code=["IL"], three_digit_zip_code=["099"]),
                _mk_single(
                    2027,
                    state_code_str=["AE"],
                    zip_code=["09012"],
                    three_digit_zip_code=["099"],
                ),
            ]
        )
    )
    assert ms_mil_z3.calculate("state_code_str", 2027).tolist() == ["AE"]
    assert ms_mil_z3.calculate("zip_code", 2027).tolist() == ["09012"]
    assert ms_mil_z3.calculate("three_digit_zip_code", 2027).tolist() == ["090"]

    # Round 64 P1 #8: Float enum state_name=[32.0] loads natively, and [32.5] raises GeographyConflictError.
    ms_flt_st = Microsimulation(dataset=_mk_single(2026, state_name=[32.0]))
    assert int(ms_flt_st.calculate("state_fips", 2026).values[0]) == 36
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_single(2026, state_name=[32.5]))
    with pytest.raises(GeographyConflictError):
        reconcile_us_household_frame_for_scoping(
            pd.DataFrame({"household_id": [1], "state_name": [32.5]}),
            2026,
            requested_cols={"state_name"},
        )

    # Round 64 P1 #9: Negative numeric block_geoid raises GeographyConflictError in native loading & scoping.
    for neg_bg in (-90010101011000, -90010101011000.0):
        with pytest.raises(GeographyConflictError):
            Microsimulation(dataset=_mk_single(2026, block_geoid=[neg_bg]))
        with pytest.raises(GeographyConflictError):
            reconcile_us_household_frame_for_scoping(
                pd.DataFrame({"household_id": [1], "block_geoid": [neg_bg]}),
                2026,
                requested_cols={"state_fips"},
            )


def test_us_round65_regressions():
    """Round 65 P0 #1-#2 and P1 #1-#3 US regressions."""
    import numpy as np
    import pandas as pd
    from policyengine_us import Microsimulation
    from policyengine_us.data.dataset_schema import USSingleYearDataset

    def _mk_single(yr, **hh_extra):
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_tax_unit_id": [1],
                    "person_family_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [10_000.0],
                    "pre_subsidy_rent": [40_000.0],
                }
            ),
            household=pd.DataFrame(
                {"household_id": [1], "household_weight": [1.0], **hh_extra}
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            family=pd.DataFrame({"family_id": [1]}),
            spm_unit=pd.DataFrame(
                {"spm_unit_id": [1], "spm_unit_tenure_type": ["RENTER"]}
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    # Round 65 P0 #1: Numeric California block 60371011101000 is padded to 060371011101000 (not rejected as AS 60).
    for ca_bg in (60371011101000, 60371011101000.0):
        ms_ca = Microsimulation(dataset=_mk_single(2026, block_geoid=[ca_bg]))
        assert ms_ca.calculate("block_geoid", 2026).tolist() == ["060371011101000"]
        assert int(ms_ca.calculate("state_fips", 2026).values[0]) == 6

    # Round 65 P0 #2: Subsample remaps _coarse_geo_slots onto baseline branch too.
    ds_sub_b = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_family_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [35, 35],
                "employment_income": [10_000.0, 10_000.0],
                "pre_subsidy_rent": [40_000.0, 40_000.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [0.0, 1.0],
                "block_geoid": ["090010101011000", "060371011101000"],
                "bedrooms": [2, 2],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        spm_unit=pd.DataFrame(
            {"spm_unit_id": [1, 2], "spm_unit_tenure_type": ["RENTER", "RENTER"]}
        ),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
    )
    sim_b = Microsimulation(dataset=ds_sub_b)
    sim_b.set_input("county_fips", 2026, [None, "09001"])
    sim_b.baseline = sim_b.get_branch("baseline")
    sim_b.subsample(1)
    assert float(
        sim_b.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(23_844.0, abs=1.0)
    assert float(
        sim_b.baseline.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 65 P1 #1: Out-of-range float ordinal 65568.0 raises GeographyConflictError (never wraps).
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_single(2026, state_name=[65568.0]))

    # Round 65 P1 #2: Sparse float state_name=[32.0, NaN] with block_geoid=["", "090010101011000"] resolves [36, 9].
    ds_sparse = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_family_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [35, 35],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "state_name": [32.0, np.nan],
                "block_geoid": ["", "090010101011000"],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
    )
    ms_sparse = Microsimulation(dataset=ds_sparse)
    assert ms_sparse.calculate("state_fips", 2026).tolist() == [36, 9]

    # Round 65 P1 #3: Numeric missing block_geoid=[0.0] / [0] / [NaN] writes back [""] cleanly.
    for blank_bg in (0.0, 0, np.nan):
        ms_blank = Microsimulation(
            dataset=_mk_single(
                2026, state_fips=[9], county_fips=["09001"], block_geoid=[blank_bg]
            )
        )
        assert ms_blank.calculate("block_geoid", 2026).tolist() == [""]


def test_round66_us_geography_regressions() -> None:
    """Round 66 US P0 #1-#4 regressions."""
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_single(
        year: int,
        *,
        employment_income: list[float] | None = None,
        pre_subsidy_rent: list[float] | None = None,
        spm_tenure: str | None = None,
        **hh_cols,
    ) -> USSingleYearDataset:
        n = len(next(iter(hh_cols.values()))) if hh_cols else 1
        person_dict: dict[str, object] = {
            "person_id": list(range(1, n + 1)),
            "person_household_id": list(range(1, n + 1)),
            "person_tax_unit_id": list(range(1, n + 1)),
            "person_family_id": list(range(1, n + 1)),
            "person_spm_unit_id": list(range(1, n + 1)),
            "person_marital_unit_id": list(range(1, n + 1)),
            "age": [35] * n,
        }
        if employment_income is not None:
            person_dict["employment_income"] = employment_income
        if pre_subsidy_rent is not None:
            person_dict["pre_subsidy_rent"] = pre_subsidy_rent
        spm_dict: dict[str, object] = {"spm_unit_id": list(range(1, n + 1))}
        if spm_tenure is not None:
            spm_dict["spm_unit_tenure_type"] = [spm_tenure] * n
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(person_dict),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": [1.0] * n,
                    **hh_cols,
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": list(range(1, n + 1))}),
            family=pd.DataFrame({"family_id": list(range(1, n + 1))}),
            spm_unit=pd.DataFrame(spm_dict),
            marital_unit=pd.DataFrame({"marital_unit_id": list(range(1, n + 1))}),
        )

    # Round 66 P0 #1: Missing float state_name=[np.nan] alongside county_fips=["36061"] must stay NY (never CA).
    ms_ctrl = Microsimulation(
        dataset=_mk_single(2026, employment_income=[100_000.0], county_fips=["36061"])
    )
    ms_nan = Microsimulation(
        dataset=_mk_single(
            2026,
            employment_income=[100_000.0],
            county_fips=["36061"],
            state_name=[np.nan],
        )
    )
    assert ms_nan.calculate("state_fips", 2026).tolist() == [36]
    assert ms_nan.calculate("state_name", 2026).tolist() == ["NY"]
    assert float(ms_nan.calculate("state_income_tax", 2026).values[0]) == pytest.approx(
        float(ms_ctrl.calculate("state_income_tax", 2026).values[0]), abs=0.01
    )

    # Round 66 P0 #2: Integer enum overflow state_name=[65568] and fractional state_fips=[36.5] raise GeographyConflictError.
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_single(2026, state_name=[65568]))
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_single(2026, state_fips=[36.5]))

    # Round 66 P0 #3: Prior-year county_fips edit at 2025 must NOT suppress explicit fine block at 2026 for HUD.
    ds_2y = USMultiYearDataset(
        datasets=[
            _mk_single(
                2025,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                block_geoid=["060371011101000"],
            ),
            _mk_single(
                2026,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                block_geoid=["090010101011000"],
            ),
        ]
    )
    ms_2y = Microsimulation(dataset=ds_2y)
    ha_before = float(ms_2y.calculate("housing_assistance", 2026).values[0])
    assert ha_before == pytest.approx(27_132.0, abs=1.0)
    ms_2y.set_input("county_fips", 2025, ["09001"])
    ha_after = float(ms_2y.calculate("housing_assistance", 2026).values[0])
    assert ha_after == pytest.approx(27_132.0, abs=1.0)

    # Round 66 P0 #4: Sentinel non-coarse keys (zip_code="UNKNOWN", cbsa_code="00000") keep CT county-only coarse ($23,844).
    for extra_geo in ({"zip_code": "UNKNOWN"}, {"cbsa_code": "00000"}):
        sim_sent = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {"2026": 35},
                        "employment_income": {"2026": 10_000},
                        "pre_subsidy_rent": {"2026": 40_000},
                    }
                },
                "households": {
                    "h": {
                        "members": ["p"],
                        "county_fips": {"2026": "09001"},
                        "bedrooms": {"2026": 2},
                        **{k: {"2026": v} for k, v in extra_geo.items()},
                    }
                },
                "spm_units": {
                    "s": {
                        "members": ["p"],
                        "spm_unit_tenure_type": {"2026": "RENTER"},
                    }
                },
                "tax_units": {"t": {"members": ["p"]}},
                "families": {"f": {"members": ["p"]}},
                "marital_units": {"m": {"members": ["p"]}},
            }
        )
        assert float(
            sim_sent.calculate("housing_assistance", 2026)[0]
        ) == pytest.approx(23_844.0, abs=1.0)


def test_round67_us_geography_regressions() -> None:
    """Round 67 US P0 #1-#6 and P1 #1 regressions."""
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_single(
        year: int,
        *,
        employment_income: list[float] | None = None,
        pre_subsidy_rent: list[float] | None = None,
        spm_tenure: str | None = None,
        **hh_cols,
    ) -> USSingleYearDataset:
        n = len(next(iter(hh_cols.values()))) if hh_cols else 1
        person_dict: dict[str, object] = {
            "person_id": list(range(1, n + 1)),
            "person_household_id": list(range(1, n + 1)),
            "person_tax_unit_id": list(range(1, n + 1)),
            "person_family_id": list(range(1, n + 1)),
            "person_spm_unit_id": list(range(1, n + 1)),
            "person_marital_unit_id": list(range(1, n + 1)),
            "age": [35] * n,
        }
        if employment_income is not None:
            person_dict["employment_income"] = employment_income
        if pre_subsidy_rent is not None:
            person_dict["pre_subsidy_rent"] = pre_subsidy_rent
        spm_dict: dict[str, object] = {"spm_unit_id": list(range(1, n + 1))}
        if spm_tenure is not None:
            spm_dict["spm_unit_tenure_type"] = [spm_tenure] * n
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(person_dict),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": [1.0] * n,
                    **hh_cols,
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": list(range(1, n + 1))}),
            family=pd.DataFrame({"family_id": list(range(1, n + 1))}),
            spm_unit=pd.DataFrame(spm_dict),
            marital_unit=pd.DataFrame({"marital_unit_id": list(range(1, n + 1))}),
        )

    # Round 67 P0 #1: Nullable string/object state_name with pd.NA/None derives ["NY", "PA"].
    for st_col in (
        pd.Series([pd.NA, "PA"], dtype="string"),
        np.array([None, "PA"], dtype=object),
    ):
        ms_na = Microsimulation(
            dataset=_mk_single(2026, state_name=st_col, county_fips=["36061", "42003"])
        )
        assert ms_na.calculate("state_name", 2026).tolist() == ["NY", "PA"]
        assert ms_na.calculate("state_fips", 2026).tolist() == [36, 42]

    # Round 67 P0 #2: Out-of-range int state_fips=4294967332 and unassigned FIPS 3 raise GeographyConflictError.
    with pytest.raises(GeographyConflictError):
        Microsimulation(
            dataset=_mk_single(
                2026, state_fips=[4294967332], employment_income=[100_000.0]
            )
        )
    with pytest.raises(GeographyConflictError):
        Microsimulation(dataset=_mk_single(2026, state_fips=[3]))

    # Round 67 P0 #3: Sentinel-only 2026 year (zip_code="UNKNOWN", cbsa_code="00000") carries 2025 Manhattan forward.
    for sent_geo in (
        {"zip_code": {"2026": "UNKNOWN"}},
        {"cbsa_code": {"2026": "00000"}},
    ):
        sim_carry = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {"2026": 35},
                        "employment_income": {"2026": 100_000},
                    }
                },
                "households": {
                    "h": {
                        "members": ["p"],
                        "block_geoid": {"2025": "360610001001000"},
                        **sent_geo,
                    }
                },
            }
        )
        assert sim_carry.calculate("state_fips", 2026).tolist() == [36]
        assert float(sim_carry.calculate("state_income_tax", 2026)[0]) == pytest.approx(
            4_859.75, abs=0.5
        )

    # Round 67 P0 #4: Post-init set_input("zip_code", 2026, ["UNKNOWN"]) preserves coarse CT HUD ($23,844).
    sim_post_sent = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "county_fips": {"2026": "09001"},
                    "bedrooms": {"2026": 2},
                }
            },
            "spm_units": {
                "s": {
                    "members": ["p"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
        }
    )
    assert float(
        sim_post_sent.calculate("housing_assistance", 2026)[0]
    ) == pytest.approx(23_844.0, abs=1.0)
    sim_post_sent.set_input("zip_code", 2026, ["UNKNOWN"])
    assert float(
        sim_post_sent.calculate("housing_assistance", 2026)[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 67 P0 #5: Prior-year county edit at 2025 does NOT suppress 2026 explicit zip_code=["06831"] fine HUD ($27,132).
    ds_2y_zip = USMultiYearDataset(
        datasets=[
            _mk_single(
                2025,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                block_geoid=["060371011101000"],
            ),
            _mk_single(
                2026,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                zip_code=["06831"],
            ),
        ]
    )
    ms_2y_zip = Microsimulation(dataset=ds_2y_zip)
    assert float(
        ms_2y_zip.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(27_132.0, abs=1.0)
    ms_2y_zip.set_input("county_fips", 2025, ["09003"])
    assert float(
        ms_2y_zip.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(27_132.0, abs=1.0)

    # Round 67 P0 #6: CT planning-region-only dataset (county_fips=["09190"]) gets coarse HUD ($23,844), matching Situation.
    ms_pr = Microsimulation(
        dataset=_mk_single(
            2026,
            employment_income=[10_000.0],
            pre_subsidy_rent=[40_000.0],
            spm_tenure="RENTER",
            bedrooms=[2],
            county_fips=["09190"],
        )
    )
    assert float(
        ms_pr.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 67 P1 #1: Fractional congressional_district_geoid axis bound 2408.5 raises GeographyConflictError.
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {"2026": 35}}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "congressional_district_geoid",
                            "min": 2408.5,
                            "max": 2408.5,
                            "count": 1,
                            "period": "2026",
                        }
                    ]
                ],
            }
        )


def test_round68_us_geography_regressions() -> None:
    """Round 68 US P0 #1-#4 regressions."""
    import numpy as np
    import pandas as pd
    from microcosm.geo import GeographyConflictError

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _mk_single(
        year: int,
        *,
        employment_income: list[float] | None = None,
        pre_subsidy_rent: list[float] | None = None,
        spm_tenure: str | None = None,
        **hh_cols,
    ) -> USSingleYearDataset:
        n = len(next(iter(hh_cols.values()))) if hh_cols else 1
        person_dict: dict[str, object] = {
            "person_id": list(range(1, n + 1)),
            "person_household_id": list(range(1, n + 1)),
            "person_tax_unit_id": list(range(1, n + 1)),
            "person_family_id": list(range(1, n + 1)),
            "person_spm_unit_id": list(range(1, n + 1)),
            "person_marital_unit_id": list(range(1, n + 1)),
            "age": [35] * n,
        }
        if employment_income is not None:
            person_dict["employment_income"] = employment_income
        if pre_subsidy_rent is not None:
            person_dict["pre_subsidy_rent"] = pre_subsidy_rent
        spm_dict: dict[str, object] = {"spm_unit_id": list(range(1, n + 1))}
        if spm_tenure is not None:
            spm_dict["spm_unit_tenure_type"] = [spm_tenure] * n
        return USSingleYearDataset(
            time_period=year,
            person=pd.DataFrame(person_dict),
            household=pd.DataFrame(
                {
                    "household_id": list(range(1, n + 1)),
                    "household_weight": [1.0] * n,
                    **hh_cols,
                }
            ),
            tax_unit=pd.DataFrame({"tax_unit_id": list(range(1, n + 1))}),
            family=pd.DataFrame({"family_id": list(range(1, n + 1))}),
            spm_unit=pd.DataFrame(spm_dict),
            marital_unit=pd.DataFrame({"marital_unit_id": list(range(1, n + 1))}),
        )

    # Round 68 P0 #1: Post-init sentinel edits (block_geoid="", zcta="UNKNOWN") preserve existing location & postal ZIP.
    sim_nyc = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 100_000},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "block_geoid": {"2025": "360610001001000"},
                }
            },
        }
    )
    nyc_tax_before = float(sim_nyc.calculate("nyc_income_tax", 2026)[0])
    assert nyc_tax_before > 3_000.0
    sim_nyc.set_input("block_geoid", 2026, [""])
    assert float(sim_nyc.calculate("nyc_income_tax", 2026)[0]) == pytest.approx(
        nyc_tax_before, abs=0.01
    )

    sim_ks = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "zip_code": {"2026": "66036"},
                    "bedrooms": {"2026": 2},
                }
            },
            "spm_units": {
                "s": {
                    "members": ["p"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
        }
    )
    assert float(sim_ks.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        12_120.0, abs=1.0
    )
    sim_ks.set_input("zcta", 2026, ["UNKNOWN"])
    assert float(sim_ks.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        12_120.0, abs=1.0
    )

    # Round 68 P0 #2: Coarse 2025 CT planning region followed by fine 2026 zip_code or tract_geoid upgrades HUD to $27,132.
    for fine_col in ({"zip_code": ["06831"]}, {"tract_geoid": ["09001010101"]}):
        ds_up = USMultiYearDataset(
            datasets=[
                _mk_single(
                    2025,
                    employment_income=[10_000.0],
                    pre_subsidy_rent=[40_000.0],
                    spm_tenure="RENTER",
                    bedrooms=[2],
                    county_fips=["09190"],
                ),
                _mk_single(
                    2026,
                    employment_income=[10_000.0],
                    pre_subsidy_rent=[40_000.0],
                    spm_tenure="RENTER",
                    bedrooms=[2],
                    **fine_col,
                ),
            ]
        )
        ms_up = Microsimulation(dataset=ds_up)
        assert float(
            ms_up.calculate("housing_assistance", 2026).values[0]
        ) == pytest.approx(27_132.0, abs=1.0)

    # Round 68 P0 #3: Fractional/out-of-range congressional_district_geoid rejected in datasets AND axes with GeographyConflictError.
    for bad_cd in ([2408.5], [4294969704]):
        with pytest.raises(GeographyConflictError):
            Microsimulation(
                dataset=_mk_single(2026, congressional_district_geoid=bad_cd)
            )
    with pytest.raises(GeographyConflictError):
        Simulation(
            situation={
                "people": {"p": {"age": {"2026": 30}}},
                "households": {"h": {"members": ["p"]}},
                "axes": [
                    [
                        {
                            "name": "congressional_district_geoid",
                            "min": 4294969704,
                            "max": 4294969704,
                            "count": 1,
                            "period": "2026",
                        },
                        {
                            "name": "age",
                            "min": 30,
                            "max": 31,
                            "count": 2,
                            "period": "2026",
                        },
                    ]
                ],
            }
        )

    # Round 68 P0 #4: Nullable object column containing pd.NA + integer ordinal 38 (PA.index) derives ["NY", "PA"].
    from policyengine_us.variables.household.demographic.geographic.state_name import (
        StateName,
    )

    ms_obj_ord = Microsimulation(
        dataset=_mk_single(
            2026,
            county_fips=["36061", "42101"],
            state_name=np.array([pd.NA, StateName.PA.index], dtype=object),
        )
    )
    assert ms_obj_ord.calculate("state_name", 2026).tolist() == ["NY", "PA"]
    assert ms_obj_ord.calculate("state_fips", 2026).tolist() == [36, 42]


def test_round69_us_fixes():
    """Regressions for Round 69 US findings (P0 #1, #2, #4; P1 #5)."""
    import pandas as pd

    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    def _mk_single(
        yr: int,
        n: int = 1,
        employment_income=None,
        pre_subsidy_rent=None,
        spm_tenure=None,
        bedrooms=None,
        **hh_cols,
    ) -> USSingleYearDataset:
        ids = np.arange(1, n + 1)
        person = pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": ids,
                "person_family_id": ids,
                "person_tax_unit_id": ids,
                "person_spm_unit_id": ids,
                "person_marital_unit_id": ids,
                "age": [35] * n,
                "employment_income": (
                    employment_income
                    if employment_income is not None
                    else [10_000.0] * n
                ),
            }
        )
        hh_data: dict[str, object] = {
            "household_id": ids,
            "household_weight": [1.0] * n,
        }
        hh_data.update(hh_cols)
        spm_data: dict[str, object] = {"spm_unit_id": ids}
        if pre_subsidy_rent is not None:
            spm_data["pre_subsidy_rent"] = pre_subsidy_rent
        if spm_tenure is not None:
            spm_data["spm_unit_tenure_type"] = (
                spm_tenure if isinstance(spm_tenure, list) else [spm_tenure] * n
            )
        if bedrooms is not None:
            hh_data["bedrooms"] = bedrooms
        return USSingleYearDataset(
            person=person,
            household=pd.DataFrame(hh_data),
            family=pd.DataFrame({"family_id": ids}),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            spm_unit=pd.DataFrame(spm_data),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=yr,
        )

    # Round 69 P0 #1: CT 2025 county_fips="09190" -> 2026 zip_code="06830" move upgrades HUD to fine SAFMR ($27,132).
    ds_ct_move = USMultiYearDataset(
        datasets=[
            _mk_single(
                2025,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                county_fips=["09190"],
            ),
            _mk_single(
                2026,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                zip_code=["06830"],
            ),
        ]
    )
    ms_ct_move = Microsimulation(dataset=ds_ct_move)
    assert float(
        ms_ct_move.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(27_132.0, abs=1.0)

    # Round 69 P0 #2: Mixed county_fips edit ["", 4013] preserves Manhattan block AND county ($31,920 housing assistance).
    ms_mixed = Microsimulation(
        dataset=_mk_single(
            2026,
            n=2,
            employment_income=[10_000.0, 10_000.0],
            pre_subsidy_rent=[40_000.0, 40_000.0],
            spm_tenure=["RENTER", "RENTER"],
            bedrooms=[2, 2],
            block_geoid=["360610001001000", ""],
            county_fips=["", "04013"],
        )
    )
    base_ha0 = float(ms_mixed.calculate("housing_assistance", 2026).values[0])
    assert base_ha0 > 20_000.0
    ms_mixed.set_input("county_fips", 2026, ["", 4013])
    assert ms_mixed.calculate("county_fips", 2026).tolist()[0] == "36061"
    assert float(
        ms_mixed.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(base_ha0, abs=1.0)

    # Round 69 P0 #4: reconcile_us_household_frame_for_scoping decodes nullable object enum ordinals like [pd.NA, 206].
    hh_df = pd.DataFrame(
        {
            "household_id": [1, 2],
            "block_geoid": ["240317012011000", "060371011101000"],
            "county": np.array([pd.NA, 206], dtype=object),
        }
    )
    reconciled = reconcile_us_household_frame_for_scoping(
        hh_df, 2026, ["state_fips", "county"]
    )
    assert reconciled["state_fips"].tolist() == [24, 6]
    assert reconciled["county"].tolist() == [
        "MONTGOMERY_COUNTY_MD",
        "LOS_ANGELES_COUNTY_CA",
    ]

    # Round 69 P1 #5: Post-init edits recognize missing-value markers ("UNKNOWN" for block_geoid, "00000" for county_fips).
    ms_nyc = Microsimulation(
        dataset=_mk_single(
            2025,
            employment_income=[100_000.0],
            block_geoid=["360610001001000"],
        )
    )
    nyc_base = float(ms_nyc.calculate("nyc_income_tax", 2026).values[0])
    assert nyc_base > 3_000.0
    ms_nyc.set_input("block_geoid", 2026, ["UNKNOWN"])
    assert float(ms_nyc.calculate("nyc_income_tax", 2026).values[0]) == pytest.approx(
        nyc_base, abs=1.0
    )

    ms_ct_sent = Microsimulation(
        dataset=_mk_single(
            2025,
            employment_income=[10_000.0],
            pre_subsidy_rent=[40_000.0],
            spm_tenure="RENTER",
            bedrooms=[2],
            county_fips=["09190"],
        )
    )
    ha_ct_base = float(ms_ct_sent.calculate("housing_assistance", 2026).values[0])
    ms_ct_sent.set_input("county_fips", 2026, ["00000"])
    assert float(
        ms_ct_sent.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(ha_ct_base, abs=1.0)


def test_round70_us_fixes():
    """Regressions for Round 70 US findings (P0 #1, #2, #3; P1 #6, #7)."""
    import pandas as pd

    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )
    from policyengine_us.variables.household.demographic.geographic.county.county import (
        County,
    )
    from policyengine_us.variables.household.demographic.geographic.state_code import (
        StateCode,
    )

    def _mk_single(
        yr: int,
        n: int = 1,
        employment_income=None,
        pre_subsidy_rent=None,
        spm_tenure=None,
        bedrooms=None,
        **hh_cols,
    ) -> USSingleYearDataset:
        ids = np.arange(1, n + 1)
        person = pd.DataFrame(
            {
                "person_id": ids,
                "person_household_id": ids,
                "person_family_id": ids,
                "person_tax_unit_id": ids,
                "person_spm_unit_id": ids,
                "person_marital_unit_id": ids,
                "age": [35] * n,
                "employment_income": (
                    employment_income
                    if employment_income is not None
                    else [10_000.0] * n
                ),
            }
        )
        hh_data: dict[str, object] = {
            "household_id": ids,
            "household_weight": [1.0] * n,
        }
        hh_data.update(hh_cols)
        if bedrooms is not None:
            hh_data["bedrooms"] = bedrooms
        spm_data: dict[str, object] = {"spm_unit_id": ids}
        if pre_subsidy_rent is not None:
            spm_data["pre_subsidy_rent"] = pre_subsidy_rent
        if spm_tenure is not None:
            spm_data["spm_unit_tenure_type"] = (
                spm_tenure if isinstance(spm_tenure, list) else [spm_tenure] * n
            )
        return USSingleYearDataset(
            person=person,
            household=pd.DataFrame(hh_data),
            family=pd.DataFrame({"family_id": ids}),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            spm_unit=pd.DataFrame(spm_data),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
            time_period=yr,
        )

    # Round 70 P0 #1: Move between CT planning regions 09130 -> 09190 stays coarse ($23,844, not $27,132).
    ds_ct_pr_move = USMultiYearDataset(
        datasets=[
            _mk_single(
                2025,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                county_fips=["09130"],
            ),
            _mk_single(
                2026,
                employment_income=[10_000.0],
                pre_subsidy_rent=[40_000.0],
                spm_tenure="RENTER",
                bedrooms=[2],
                county_fips=["09190"],
            ),
        ]
    )
    ms_ct_pr = Microsimulation(dataset=ds_ct_pr_move)
    assert float(
        ms_ct_pr.calculate("housing_assistance", 2026).values[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 70 P0 #2: Numeric county suffix ["", 61] on Manhattan renters preserves county_fips="36061" and $31,920.
    ms_suffix = Microsimulation(
        dataset=_mk_single(
            2026,
            n=2,
            employment_income=[10_000.0, 10_000.0],
            pre_subsidy_rent=[40_000.0, 40_000.0],
            spm_tenure=["RENTER", "RENTER"],
            bedrooms=[2, 2],
            block_geoid=["360610001001000", "360610001001000"],
        )
    )
    base_ha = ms_suffix.calculate("housing_assistance", 2026).values.tolist()
    ms_suffix.set_input("county_fips", 2026, ["", 61])
    assert ms_suffix.calculate("county_fips", 2026).tolist() == ["36061", "36061"]
    assert ms_suffix.calculate("housing_assistance", 2026).values.tolist() == (
        pytest.approx(base_ha, abs=1.0)
    )

    # Round 70 P0 #3: Nullable US enum columns containing Enum members (StateCode.NY, County.LOS_ANGELES_COUNTY_CA) decode cleanly in scoping.
    hh_sc = pd.DataFrame(
        {
            "household_id": [1, 2],
            "state_code": np.array([pd.NA, StateCode.NY], dtype=object),
        }
    )
    rec_sc = reconcile_us_household_frame_for_scoping(hh_sc, 2026, ["state_code"])
    assert rec_sc["state_code"].tolist() == ["CA", "NY"]

    hh_cty = pd.DataFrame(
        {
            "household_id": [1, 2],
            "block_geoid": ["240317012011000", "060371011101000"],
            "county": np.array([pd.NA, County.LOS_ANGELES_COUNTY_CA], dtype=object),
        }
    )
    rec_cty = reconcile_us_household_frame_for_scoping(hh_cty, 2026, ["county"])
    assert rec_cty["county"].tolist() == [
        "MONTGOMERY_COUNTY_MD",
        "LOS_ANGELES_COUNTY_CA",
    ]

    # Round 70 P1 #6: Post-init edits accept 0.0 / "<NA>" on anchored rows and "UNKNOWN" on anchorless rows.
    for marker in (0.0, "<NA>"):
        ms_mk = Microsimulation(
            dataset=_mk_single(
                2025,
                employment_income=[100_000.0],
                block_geoid=["360610001001000"],
            )
        )
        nyc_tax = float(ms_mk.calculate("nyc_income_tax", 2026).values[0])
        ms_mk.set_input("block_geoid", 2026, [marker])
        assert float(
            ms_mk.calculate("nyc_income_tax", 2026).values[0]
        ) == pytest.approx(nyc_tax, abs=1.0)

    ms_anchorless = Microsimulation(dataset=_mk_single(2025))
    ms_anchorless.set_input("block_geoid", 2026, ["UNKNOWN"])
    assert ms_anchorless.calculate("state_code", 2026, decode_enums=True).tolist() == [
        "CA"
    ]

    # Round 70 P1 #7: Setting state_fips=0 preserves existing Armed Forces state_code_str="AE".
    sim_mil = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 30}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code_str": {"2026": "AE"},
                }
            },
        }
    )
    sim_mil.set_input("state_fips", 2026, [0])
    assert sim_mil.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert sim_mil.calculate("state_fips", 2026).tolist() == [0]


def test_round71_us_fixes():
    """Regressions for Round 71 US findings (P0 #1, #2a, #3; P1 #5)."""
    import pandas as pd

    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )
    from policyengine_us.variables.household.demographic.geographic.state_code import (
        StateCode,
    )

    # Round 71 P0 #1: Prior-year AE + 2026 Manhattan block rejects state_fips=0 (does NOT revive AE).
    sim_moved = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 100_000},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code_str": {"2025": "AE"},
                    "block_geoid": {"2026": "360610001001000"},
                }
            },
        }
    )
    assert float(sim_moved.calculate("state_income_tax", 2026)[0]) > 4_000.0
    with pytest.raises(GeographyConflictError):
        sim_moved.set_input("state_fips", 2026, [0])

    # Round 71 P0 #2a: Numeric short county suffix county_fips=61 resolves to 36061 and pays $31,920 HUD.
    sim_num_suffix = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "s": {
                    "members": ["p"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2026": "NY"},
                    "county_fips": {"2026": 61},
                    "bedrooms": {"2026": 2},
                }
            },
        }
    )
    assert sim_num_suffix.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(
        sim_num_suffix.calculate("housing_assistance", 2026)[0]
    ) == pytest.approx(31_920.0, abs=1.0)

    # Round 71 P0 #3: reconcile_us_household_frame_for_scoping accepts matching state_code="NY" + state_code_str="New York".
    for sc_val in ("NY", StateCode.NY):
        frame = pd.DataFrame(
            {
                "household_id": [1],
                "state_code": np.array([sc_val], dtype=object),
                "state_code_str": np.array(["New York"], dtype=object),
            }
        )
        rec = reconcile_us_household_frame_for_scoping(frame, 2026, ["state_fips"])
        assert rec["state_fips"].tolist() == [36]

    # Round 71 P1 #5: congressional_district_geoid zero sentinels [0.0] and ["0.0"] preserve NYC block.
    for cd_zero in ([0.0], ["0.0"]):
        sim_cd = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {"2026": 35},
                        "employment_income": {"2026": 100_000},
                    }
                },
                "households": {
                    "h": {
                        "members": ["p"],
                        "block_geoid": {"2026": "360610001001000"},
                    }
                },
            }
        )
        nyc_before = float(sim_cd.calculate("nyc_income_tax", 2026)[0])
        sim_cd.set_input("congressional_district_geoid", 2026, cd_zero)
        assert float(sim_cd.calculate("nyc_income_tax", 2026)[0]) == pytest.approx(
            nyc_before, abs=1.0
        )


def test_round72_us_fixes():
    """Regressions for Round 72 US findings (P0 #1, #2, #3)."""
    import pandas as pd

    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    # Round 72 P0 #1a: Multi-year numeric county_fips 2025=36061, 2026=61 preserves $31,920 in 2026.
    sim_multi_cf = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "s": {
                    "members": ["p"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2025": "NY", "2026": "NY"},
                    "county_fips": {"2025": 36061, "2026": 61},
                    "bedrooms": {"2026": 2},
                }
            },
        }
    )
    assert sim_multi_cf.calculate("county_fips", 2026).tolist() == ["36061"]
    assert float(
        sim_multi_cf.calculate("housing_assistance", 2026)[0]
    ) == pytest.approx(31_920.0, abs=1.0)

    # Round 72 P0 #1b: Two households in 2026 (hh1 county_fips=61, hh2 county_fips=36061) both preserve $31,920.
    sim_two_hh = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                },
                "p2": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                },
            },
            "spm_units": {
                "s1": {
                    "members": ["p1"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                },
                "s2": {
                    "members": ["p2"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "state_code": {"2026": "NY"},
                    "county_fips": {"2026": 61},
                    "bedrooms": {"2026": 2},
                },
                "h2": {
                    "members": ["p2"],
                    "state_code": {"2026": "NY"},
                    "county_fips": {"2026": 36061},
                    "bedrooms": {"2026": 2},
                },
            },
        }
    )
    assert sim_two_hh.calculate("county_fips", 2026).tolist() == ["36061", 36061]
    assert float(sim_two_hh.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        31_920.0, abs=1.0
    )

    # Round 72 P0 #2: Earlier 2025 mainland block followed by 2026 AE allows set_input("state_fips", 2026, [0]).
    sim_to_mil = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "block_geoid": {"2025": "360610001001000"},
                    "state_code_str": {"2026": "AE"},
                }
            },
        }
    )
    sim_to_mil.set_input("state_fips", 2026, [0])
    assert sim_to_mil.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert sim_to_mil.calculate("state_fips", 2026).tolist() == [0]

    # Round 72 P0 #3: Pandas StringDtype state_name="New York" + state_code_str="NY" AND state_code="NY" + state_code_str="36" reconcile to FIPS 36.
    df_str = pd.DataFrame(
        {
            "household_id": [1],
            "state_name": pd.Series(["New York"], dtype="string"),
            "state_code_str": pd.Series(["NY"], dtype="string"),
        }
    )
    rec_str = reconcile_us_household_frame_for_scoping(df_str, 2026, ["state_fips"])
    assert rec_str["state_fips"].tolist() == [36]

    df_num_scs = pd.DataFrame(
        {
            "household_id": [1],
            "state_code": np.array(["NY"], dtype=object),
            "state_code_str": np.array(["36"], dtype=object),
        }
    )
    rec_num = reconcile_us_household_frame_for_scoping(df_num_scs, 2026, ["state_fips"])
    assert rec_num["state_fips"].tolist() == [36]


def test_round73_us_fixes():
    """Regressions for Round 73 US findings (P0 #1, #3, #4; P1 #6)."""
    import pandas as pd

    from policyengine_us.data.dataset_schema import USSingleYearDataset
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    # Round 73 P0 #1: Guam multi-year county_fips={2025: 66010, 2026: 10} resolves to 66010 and pays $16,068.
    sim_gu = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "s": {
                    "members": ["p"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {"2025": "GU", "2026": "GU"},
                    "county_fips": {"2025": 66010, "2026": 10},
                    "bedrooms": {"2026": 2},
                }
            },
        }
    )
    assert sim_gu.calculate("county_fips", 2026).tolist() == ["66010"]
    assert float(sim_gu.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        16_068.0, abs=1.0
    )

    # Round 73 P0 #3: Prior-year numeric county_fips=36061 + 2026 AE allows set_input("state_fips", 2026, [0]).
    sim_cf_mil = Simulation(
        situation={
            "people": {"p": {"age": {"2026": 35}}},
            "households": {
                "h": {
                    "members": ["p"],
                    "county_fips": {"2025": 36061},
                    "state_code_str": {"2026": "AE"},
                }
            },
        }
    )
    sim_cf_mil.set_input("state_fips", 2026, [0])
    assert sim_cf_mil.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert sim_cf_mil.calculate("state_fips", 2026).tolist() == [0]

    # Round 73 P0 #4: Native Microsimulation loads full state name "New York" in state_name without ValueError.
    ds_ny = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_family_id": [1],
                "person_tax_unit_id": [1],
                "person_spm_unit_id": [1],
                "person_marital_unit_id": [1],
                "age": [35],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "state_name": ["New York"],
                "state_code_str": ["NY"],
            }
        ),
        family=pd.DataFrame({"family_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
    )
    ms_ny = Microsimulation(dataset=ds_ny)
    assert ms_ny.calculate("state_fips", 2026).tolist() == [36]

    # Round 73 P1 #6: Column order state_name=["New York"], state_code_str=[36.0] reconciles cleanly to FIPS 36.
    df_order = pd.DataFrame(
        {
            "household_id": [1],
            "state_name": ["New York"],
            "state_code_str": [36.0],
        }
    )
    rec_ord = reconcile_us_household_frame_for_scoping(df_order, 2026, ["state_fips"])
    assert rec_ord["state_fips"].tolist() == [36]


def test_round74_us_fixes():
    """Round 74 regressions:
    - P0 #1: Managed scoping and Microsimulation load valid state aliases (`state_name=["New York"]`,
      and `state_name=["New York"], state_code_str=[36.0]`) without raising ValueError.
    - P0 #2: Reasserting state_code_str="VI" in 2026 after intervening 2025 AE military period
      does NOT resurrect 2024 county_fips=78030 or St. Thomas housing assistance.
    - P1 #6: Military ZIP 09012 set in 2026 alongside state_code_str="AE" carries into 2027
      for both zip_code and three_digit_zip_code.
    """
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USSingleYearDataset
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    # P0 #1a: state_name=["New York"] alone reconciles cleanly for scoping.
    df_name_only = pd.DataFrame({"household_id": [1], "state_name": ["New York"]})
    rec_name = reconcile_us_household_frame_for_scoping(
        df_name_only, 2026, ["state_fips"]
    )
    assert rec_name["state_fips"].tolist() == [36]

    # P0 #1b: state_name=["New York"] + state_code_str=[36.0] reconciles and loads in Microsimulation.
    ds_float_scs = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_family_id": [1],
                "person_tax_unit_id": [1],
                "person_spm_unit_id": [1],
                "person_marital_unit_id": [1],
                "age": [35],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "state_name": ["New York"],
                "state_code_str": [36.0],
            }
        ),
        family=pd.DataFrame({"family_id": [1]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
    )
    rec_float = reconcile_us_household_frame_for_scoping(
        ds_float_scs.household, 2026, ["state_fips"]
    )
    assert rec_float["state_fips"].tolist() == [36]
    ms_float = Microsimulation(dataset=ds_float_scs)
    assert ms_float.calculate("state_fips", 2026).tolist() == [36]
    assert ms_float.calculate("state_code", 2026).tolist() == ["NY"]

    # P0 #2: Intervening 2025 AE military move blocks resurrecting 2024 county_fips=78030
    # when reasserting state_code_str="VI" in 2026.
    sim_apo = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2024": 35, "2025": 35, "2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {"2026": 2},
                    "county_fips": {"2024": 78030},
                    "state_code_str": {"2025": "AE", "2026": "VI"},
                }
            },
        }
    )
    ha_before = float(sim_apo.calculate("housing_assistance", 2026)[0])
    assert ha_before == pytest.approx(0.0)
    assert sim_apo.calculate("county_fips", 2026).tolist() == [""]
    sim_apo.set_input("state_code_str", 2026, ["VI"])
    assert sim_apo.calculate("county_fips", 2026).tolist() == [""]
    assert float(sim_apo.calculate("housing_assistance", 2026)[0]) == pytest.approx(0.0)

    # P1 #6: Military ZIP 09012 set in 2026 with AE carries into 2027 (both zip_code and ZIP3).
    sim_mil = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 35, "2026": 35, "2027": 35}}},
            "households": {
                "hh": {
                    "members": ["adult"],
                    "county_fips": {"2025": 36061},
                    "state_code_str": {"2026": "AE"},
                    "zip_code": {"2026": "09012"},
                }
            },
        }
    )
    assert sim_mil.calculate("state_code_str", 2027).tolist() == ["AE"]
    assert sim_mil.calculate("state_fips", 2027).tolist() == [0]
    assert sim_mil.calculate("zip_code", 2027).tolist() == ["09012"]
    assert sim_mil.calculate("three_digit_zip_code", 2027).tolist() == ["090"]


def test_round75_us_fixes():
    """Round 75 US regressions:
    - P0 #1: Mixed dataset state_code_str=[36.0, "AE"] canonicalizes 36.0 -> NY (FIPS 36),
      computes NY income tax, and does not crash household_net_income on child_support.36.0.
    - P0 #2: Repeating territory state_code_str="VI" in 2026 after 2025 VI + ZIP 00801
      in the initial situation preserves county 78030, ZIP 00801, and $14,604 housing assistance.
    - P0 #3: Post-init set_input("state_code_str", 2026, ["VI"]) after 2024 VI + 00801
      and intervening 2025 AE does NOT resurrect ZIP 00801, county 78030, or housing assistance.
    - P1 #1: Situation with 2025 state_code_str="AE" and three_digit_zip_code="090" carries
      "090" into 2026-2028.
    """
    import pandas as pd

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USSingleYearDataset

    # P0 #1: Mixed state_code_str=[36.0, "AE"] in 2026 USSingleYearDataset.
    ds_mixed = USSingleYearDataset(
        time_period=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_family_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [35, 35],
                "employment_income": [75_000.0, 75_000.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1.0, 1.0],
                "state_code_str": [36.0, "AE"],
            }
        ),
        family=pd.DataFrame({"family_id": [1, 2]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
    )
    ms_mixed = Microsimulation(dataset=ds_mixed)
    assert ms_mixed.calculate("state_fips", 2026).tolist() == [36, 0]
    assert ms_mixed.calculate("state_code_str", 2026).tolist() == ["NY", "AE"]
    net_inc = ms_mixed.calculate("household_net_income", 2026).tolist()
    assert len(net_inc) == 2
    assert float(ms_mixed.calculate("state_income_tax", 2026).iloc[0]) > 3_000.0

    # P0 #2: Repeating VI in 2026 in initial situation preserves 2025 VI ZIP 00801 & $14,604 assistance.
    sim_rep_vi = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 35, "2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {"2026": 2},
                    "state_code_str": {"2025": "VI", "2026": "VI"},
                    "zip_code": {"2025": "00801"},
                }
            },
        }
    )
    assert sim_rep_vi.calculate("county_fips", 2026).tolist() == ["78030"]
    assert sim_rep_vi.calculate("zip_code", 2026).tolist() == ["00801"]
    assert float(sim_rep_vi.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        14_604.0, abs=1.0
    )

    # P0 #3: Post-init state_code_str="VI" in 2026 does NOT resurrect 2024 00801 across 2025 AE.
    sim_apo_zip = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2024": 35, "2025": 35, "2026": 35},
                    "employment_income": {"2026": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {"2026": "RENTER"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {"2026": 2},
                    "state_code_str": {"2024": "VI", "2025": "AE", "2026": "VI"},
                    "zip_code": {"2024": "00801"},
                }
            },
        }
    )
    assert sim_apo_zip.calculate("county_fips", 2026).tolist() == [""]
    assert sim_apo_zip.calculate("zip_code", 2026).tolist() == [""]
    assert float(sim_apo_zip.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        0.0
    )
    sim_apo_zip.set_input("state_code_str", 2026, ["VI"])
    assert sim_apo_zip.calculate("county_fips", 2026).tolist() == [""]
    assert sim_apo_zip.calculate("zip_code", 2026).tolist() == [""]
    assert float(sim_apo_zip.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        0.0
    )

    # P1 #1: Military ZIP3 carries into 2026-2028 when set in 2025 without 5-digit zip_code.
    sim_mil_z3 = Simulation(
        situation={
            "people": {
                "adult": {"age": {"2025": 35, "2026": 35, "2027": 35, "2028": 35}}
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "state_code_str": {"2025": "AE"},
                    "three_digit_zip_code": {"2025": "090"},
                }
            },
        }
    )
    for yr in (2025, 2026, 2027, 2028):
        assert sim_mil_z3.calculate("state_code_str", yr).tolist() == ["AE"]
        assert sim_mil_z3.calculate("three_digit_zip_code", yr).tolist() == ["090"]


def test_round76_us_fixes():
    """Round 76 US regressions:
    - P0 #1: Inserting 2026 AE via set_input between 2025 VI+00801 and 2027 VI-only
      clears 2027's inherited county 78030, ZIP 00801, and housing assistance ($0).
    - P0 #2: 2025 VI+00801 -> 2026 VI+ZIP3 008 -> 2027 unset does NOT revive 78030 in 2027.
    - P1 #1: Reasserting state_code_str="AE" in 2026 preserves military ZIP3 "090" in 2026-2027.
    """
    from policyengine_us import Simulation

    # P0 #1: Post-init 2026 AE clears inherited 2027 VI county/ZIP/assistance.
    sim_ins_ae = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 35, "2026": 35, "2027": 35},
                    "employment_income": {"2027": 10_000},
                    "pre_subsidy_rent": {"2027": 40_000},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {"2027": "RENTER"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {"2027": 2},
                    "state_code_str": {"2025": "VI", "2027": "VI"},
                    "zip_code": {"2025": "00801"},
                }
            },
        }
    )
    assert float(sim_ins_ae.calculate("housing_assistance", 2027)[0]) == pytest.approx(
        14_604.0, abs=1.0
    )
    sim_ins_ae.set_input("state_code_str", 2026, ["AE"])
    assert sim_ins_ae.calculate("state_code_str", 2027).tolist() == ["VI"]
    assert sim_ins_ae.calculate("county_fips", 2027).tolist() == [""]
    assert sim_ins_ae.calculate("zip_code", 2027).tolist() == [""]
    assert float(sim_ins_ae.calculate("housing_assistance", 2027)[0]) == pytest.approx(
        0.0
    )

    # P0 #2: 2025 VI+00801 -> 2026 VI+ZIP3 008 -> 2027 unset keeps blank county and $0 in 2026-2027.
    sim_z3_bar = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 35, "2026": 35, "2027": 35},
                    "employment_income": {"2026": 10_000, "2027": 10_000},
                    "pre_subsidy_rent": {"2026": 40_000, "2027": 40_000},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {"2026": "RENTER", "2027": "RENTER"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {"2026": 2, "2027": 2},
                    "state_code_str": {"2025": "VI", "2026": "VI"},
                    "zip_code": {"2025": "00801"},
                    "three_digit_zip_code": {"2026": "008"},
                }
            },
        }
    )
    assert sim_z3_bar.calculate("county_fips", 2026).tolist() == [""]
    assert float(sim_z3_bar.calculate("housing_assistance", 2026)[0]) == pytest.approx(
        0.0
    )
    assert sim_z3_bar.calculate("county_fips", 2027).tolist() == [""]
    assert float(sim_z3_bar.calculate("housing_assistance", 2027)[0]) == pytest.approx(
        0.0
    )

    # P1 #1: Reasserting AE via set_input("state_code_str", 2026, ["AE"]) preserves ZIP3 "090".
    sim_re_ae = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 35, "2026": 35, "2027": 35}}},
            "households": {
                "hh": {
                    "members": ["adult"],
                    "state_code_str": {"2025": "AE"},
                    "three_digit_zip_code": {"2025": "090"},
                }
            },
        }
    )
    sim_re_ae.set_input("state_code_str", 2026, ["AE"])
    assert sim_re_ae.calculate("state_code_str", 2026).tolist() == ["AE"]
    assert sim_re_ae.calculate("three_digit_zip_code", 2026).tolist() == ["090"]
    assert sim_re_ae.calculate("three_digit_zip_code", 2027).tolist() == ["090"]


def test_round77_us_fixes():
    """Round 77 US regressions (P0 #1-#6)."""
    import pandas as pd

    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset
    from policyengine_us.system import system

    # P0 #1: Reasserting AE on HH A beside HH B moving CA->NY keeps HH A in AE with ZIP3 090 and $0 state tax.
    sim_ae_multi = Simulation(
        situation={
            "people": {
                "pa": {
                    "age": {"2025": 35, "2027": 35},
                    "employment_income": {"2027": 100_000},
                },
                "pb": {
                    "age": {"2025": 35, "2027": 35},
                    "employment_income": {"2027": 100_000},
                },
            },
            "tax_units": {"ta": {"members": ["pa"]}, "tb": {"members": ["pb"]}},
            "families": {"fa": {"members": ["pa"]}, "fb": {"members": ["pb"]}},
            "spm_units": {"sa": {"members": ["pa"]}, "sb": {"members": ["pb"]}},
            "marital_units": {"ma": {"members": ["pa"]}, "mb": {"members": ["pb"]}},
            "households": {
                "ha": {
                    "members": ["pa"],
                    "state_code_str": {"2025": "AE"},
                    "three_digit_zip_code": {"2025": "090"},
                },
                "hb": {
                    "members": ["pb"],
                    "state_code_str": {"2025": "CA", "2027": "NY"},
                },
            },
        }
    )
    sim_ae_multi.set_input("state_code_str", 2026, ["AE", None])
    assert sim_ae_multi.calculate("state_code_str", 2027).tolist() == ["AE", "NY"]
    assert sim_ae_multi.calculate("three_digit_zip_code", 2027).tolist()[0] == "090"
    assert float(sim_ae_multi.calculate("state_income_tax", 2027)[0]) == pytest.approx(
        0.0
    )

    # P0 #2a/b/c: Consecutive state-only repeats clear on AE, update on ZIP 00820, and clear AE ZIP3 on AP.
    def _renter_sit(hh_geo):
        return {
            "people": {
                "adult": {
                    "age": {str(y): 35 for y in range(2025, 2030)},
                    "employment_income": {str(y): 10_000 for y in range(2026, 2030)},
                    "pre_subsidy_rent": {str(y): 40_000 for y in range(2026, 2030)},
                }
            },
            "spm_units": {
                "spm": {
                    "members": ["adult"],
                    "spm_unit_tenure_type": {
                        str(y): "RENTER" for y in range(2026, 2030)
                    },
                }
            },
            "households": {
                "hh": {
                    "members": ["adult"],
                    "bedrooms": {str(y): 2 for y in range(2026, 2030)},
                    **hh_geo,
                }
            },
        }

    sim_chain_ae = Simulation(
        situation=_renter_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2028": "VI"},
                "zip_code": {"2025": "00801"},
            }
        )
    )
    sim_chain_ae.set_input("state_code_str", 2026, ["AE"])
    for yr in (2027, 2028, 2029):
        assert sim_chain_ae.calculate("county_fips", yr).tolist() == [""]
        assert float(
            sim_chain_ae.calculate("housing_assistance", yr)[0]
        ) == pytest.approx(0.0)

    sim_chain_zip = Simulation(
        situation=_renter_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2028": "VI"},
                "zip_code": {"2025": "00801"},
            }
        )
    )
    sim_chain_zip.set_input("zip_code", 2026, ["00820"])
    assert sim_chain_zip.calculate("county_fips", 2027).tolist() == ["78010"]
    assert float(
        sim_chain_zip.calculate("housing_assistance", 2027)[0]
    ) == pytest.approx(11_988.0, abs=1.0)

    sim_ap_clear = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 35, "2026": 35, "2027": 35}}},
            "households": {
                "hh": {
                    "members": ["adult"],
                    "state_code_str": {"2025": "AE", "2027": "AE"},
                    "three_digit_zip_code": {"2025": "090"},
                }
            },
        }
    )
    sim_ap_clear.set_input("state_code_str", 2026, ["AP"])
    assert sim_ap_clear.calculate("state_code_str", 2027).tolist() == ["AE"]
    assert sim_ap_clear.calculate("three_digit_zip_code", 2027).tolist() == [""]

    # P0 #3: Numeric county_fips=78030 in 2025 followed by 2026 VI + ZIP3 008 keeps 2026-2027 blank ($0).
    sim_num_cf = Simulation(
        situation=_renter_sit(
            {
                "state_code_str": {"2025": "VI", "2026": "VI"},
                "county_fips": {"2025": 78030},
                "three_digit_zip_code": {"2026": "008"},
            }
        )
    )
    for yr in (2026, 2027):
        assert sim_num_cf.calculate("county_fips", yr).tolist() == [""]
        assert float(
            sim_num_cf.calculate("housing_assistance", yr)[0]
        ) == pytest.approx(0.0)

    # P0 #4: Reasserting VI in 2027 behind explicit blank 2026 VI + ZIP3 008 does NOT revive 78030.
    sim_re_vi = Simulation(
        situation=_renter_sit(
            {
                "state_code_str": {"2025": "VI", "2026": "VI"},
                "zip_code": {"2025": "00801"},
                "three_digit_zip_code": {"2026": "008"},
            }
        )
    )
    sim_re_vi.set_input("state_code_str", 2027, ["VI"])
    for yr in (2027, 2028):
        assert sim_re_vi.calculate("county_fips", yr).tolist() == [""]
        assert float(sim_re_vi.calculate("housing_assistance", yr)[0]) == pytest.approx(
            0.0
        )

    # P0 #5: Staged rebuild preserves _inherited_outlying_substate_slots.
    sim_rebuilt = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 35}}},
            "households": {"hh": {"members": ["adult"], "state_code": {"2025": "NY"}}},
        }
    )
    SimulationBuilder().build_from_dict(
        system,
        _renter_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI"},
                "zip_code": {"2025": "00801"},
            }
        ),
        simulation=sim_rebuilt,
    )
    sim_rebuilt.set_input("state_code_str", 2026, ["AE"])
    assert sim_rebuilt.calculate("county_fips", 2027).tolist() == [""]
    assert float(sim_rebuilt.calculate("housing_assistance", 2027)[0]) == pytest.approx(
        0.0
    )

    # P0 #6: Dataset reconciliation preserves explicit blank territory county with ZIP3 008.
    def _mk_ds_yr(yr, **hh_extra):
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_family_id": [1],
                    "person_tax_unit_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [10_000.0],
                    "pre_subsidy_rent": [40_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "bedrooms": [2],
                    **hh_extra,
                }
            ),
            family=pd.DataFrame({"family_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            spm_unit=pd.DataFrame(
                {
                    "spm_unit_id": [1],
                    "spm_unit_tenure_type": ["RENTER"],
                    "receives_housing_assistance": [True],
                }
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    ms_blank_cf = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds_yr(2025, state_fips=[78], county_fips=["78030"]),
                _mk_ds_yr(
                    2026,
                    state_fips=[78],
                    three_digit_zip_code=["008"],
                    county_fips=[""],
                ),
            ]
        )
    )
    assert ms_blank_cf.calculate("county_fips", 2026).tolist() == [""]
    assert float(
        ms_blank_cf.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(0.0)


def test_round78_us_fixes():
    """Regression coverage for Round 78 Codex US geography findings (P0 #1-#6)."""
    import pandas as pd
    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )

    def _renter_hh(members, geo):
        return {
            "members": members,
            "bedrooms": {"2025": 2},
            **geo,
        }

    def _two_hh_sit(geo_a, geo_b):
        return {
            "people": {
                "a": {
                    "age": {"2025": 35},
                    "employment_income": {"2025": 10_000},
                    "pre_subsidy_rent": {"2025": 40_000},
                },
                "b": {
                    "age": {"2025": 35},
                    "employment_income": {"2025": 10_000},
                    "pre_subsidy_rent": {"2025": 40_000},
                },
            },
            "spm_units": {
                "spm_a": {
                    "members": ["a"],
                    "spm_unit_tenure_type": {"2025": "RENTER"},
                    "receives_housing_assistance": {"2025": True},
                },
                "spm_b": {
                    "members": ["b"],
                    "spm_unit_tenure_type": {"2025": "RENTER"},
                    "receives_housing_assistance": {"2025": True},
                },
            },
            "households": {
                "hh_a": _renter_hh(["a"], geo_a),
                "hh_b": _renter_hh(["b"], geo_b),
            },
        }

    def _one_hh_sit(geo):
        return {
            "people": {
                "a": {
                    "age": {"2025": 35},
                    "employment_income": {"2025": 10_000},
                    "pre_subsidy_rent": {"2025": 40_000},
                },
            },
            "spm_units": {
                "spm_a": {
                    "members": ["a"],
                    "spm_unit_tenure_type": {"2025": "RENTER"},
                    "receives_housing_assistance": {"2025": True},
                },
            },
            "households": {
                "hh_a": _renter_hh(["a"], geo),
            },
        }

    # P0 #1: Sibling move at 2028 does not revive stale USVI geography for A.
    sim_1 = Simulation(
        situation=_two_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2029": "VI"},
                "zip_code": {"2025": "00801"},
            },
            {"state_code_str": {"2025": "CA", "2028": "NY"}},
        )
    )
    sim_1.set_input("state_code_str", 2026, ["AE", None])
    sim_1_ref = Simulation(
        situation=_two_hh_sit(
            {
                "state_code_str": {
                    "2025": "VI",
                    "2026": "AE",
                    "2027": "VI",
                    "2029": "VI",
                },
                "zip_code": {"2025": "00801"},
            },
            {"state_code_str": {"2025": "CA", "2028": "NY"}},
        )
    )
    for yr in (2027, 2028, 2029, 2030):
        assert sim_1.calculate("county_fips", yr)[0] == ""
        assert float(sim_1.calculate("housing_assistance", yr)[0]) == pytest.approx(
            float(sim_1_ref.calculate("housing_assistance", yr)[0])
        )
        assert float(sim_1.calculate("housing_assistance", yr)[0]) == pytest.approx(0.0)

    # P0 #2: Earlier AE edit does not erase an explicit later ZIP 00820.
    sim_2 = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2028": "VI"},
                "zip_code": {"2025": "00801"},
            }
        )
    )
    sim_2.set_input("zip_code", 2028, ["00820"])
    sim_2.set_input("state_code_str", 2026, ["AE"])
    sim_2_ref = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {
                    "2025": "VI",
                    "2026": "AE",
                    "2027": "VI",
                    "2028": "VI",
                },
                "zip_code": {"2025": "00801", "2028": "00820"},
            }
        )
    )
    assert sim_2.calculate("county_fips", 2027)[0] == ""
    for yr in (2028, 2029):
        assert sim_2.calculate("county_fips", yr)[0] == "78010"
        assert float(sim_2.calculate("housing_assistance", yr)[0]) == pytest.approx(
            float(sim_2_ref.calculate("housing_assistance", yr)[0])
        )
        assert float(sim_2.calculate("housing_assistance", yr)[0]) > 10_000.0

    # P0 #3: Correcting an intervening AE move back to VI ZIP 00820 refreshes later repeats.
    sim_3 = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2028": "VI"},
                "zip_code": {"2025": "00801"},
            }
        )
    )
    sim_3.set_input("state_code_str", 2026, ["AE"])
    sim_3.set_input("zip_code", 2026, ["00820"])
    sim_3_ref = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI", "2028": "VI"},
                "zip_code": {"2025": "00801", "2026": "00820"},
            }
        )
    )
    for yr in (2026, 2027, 2028, 2029):
        assert sim_3.calculate("county_fips", yr)[0] == "78010"
        assert float(sim_3.calculate("housing_assistance", yr)[0]) == pytest.approx(
            float(sim_3_ref.calculate("housing_assistance", yr)[0])
        )
        assert float(sim_3.calculate("housing_assistance", yr)[0]) > 10_000.0

    # P0 #4: Reasserting VI beside an AE household preserves state_code_str and net income.
    sim_4 = Simulation(
        situation=_two_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2026": "VI"},
                "county_fips": {"2025": "78030"},
            },
            {
                "state_code_str": {"2025": "AE", "2027": "AE"},
                "three_digit_zip_code": {"2025": "090"},
            },
        )
    )
    ni_before = sim_4.calculate("household_net_income", 2026).tolist()
    sim_4.set_input("state_code_str", 2026, ["VI", None])
    assert sim_4.calculate("state_code_str", 2026).tolist() == ["VI", "AE"]
    ni_after = sim_4.calculate("household_net_income", 2026).tolist()
    assert ni_after == pytest.approx(ni_before)

    # P0 #5: Construction preserves blank territory county input in mixed households.
    sim_5_solo = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2026": "VI"},
                "zip_code": {"2025": "00801"},
                "three_digit_zip_code": {"2026": "008"},
            }
        )
    )
    sim_5_mixed = Simulation(
        situation=_two_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2026": "VI"},
                "zip_code": {"2025": "00801"},
                "three_digit_zip_code": {"2026": "008"},
            },
            {"state_code_str": {"2025": "CA", "2027": "NY"}},
        )
    )
    for yr in (2026, 2027, 2028):
        assert sim_5_solo.calculate("county_fips", yr)[0] == ""
        assert sim_5_mixed.calculate("county_fips", yr)[0] == ""
        assert float(
            sim_5_mixed.calculate("housing_assistance", yr)[0]
        ) == pytest.approx(0.0)

    # P0 #6: ZIP3-only 2026 dataset without county_fips column clears prior 78030 county.
    def _mk_ds_yr(yr, **hh_extra):
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_family_id": [1],
                    "person_tax_unit_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [10_000.0],
                    "pre_subsidy_rent": [40_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "household_weight": [1.0],
                    "bedrooms": [2],
                    **hh_extra,
                }
            ),
            family=pd.DataFrame({"family_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            spm_unit=pd.DataFrame(
                {
                    "spm_unit_id": [1],
                    "spm_unit_tenure_type": ["RENTER"],
                    "receives_housing_assistance": [True],
                }
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    ms_no_cf_col = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds_yr(2025, state_fips=[78], county_fips=["78030"]),
                _mk_ds_yr(2026, state_fips=[78], three_digit_zip_code=["008"]),
            ]
        )
    )
    assert ms_no_cf_col.calculate("county_fips", 2026).tolist() == [""]
    assert float(
        ms_no_cf_col.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(0.0)

    # Round 79 P1 #1: Reasserting state_code_str="VI" in 2027 does not create a move
    # barrier blocking a subsequent earlier 2026 ZIP 00820 correction.
    sim_r79_1 = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI"},
                "zip_code": {"2025": "00801"},
            }
        )
    )
    sim_r79_1.set_input("state_code_str", 2027, ["VI"])
    sim_r79_1.set_input("zip_code", 2026, ["00820"])
    sim_r79_1_ref = Simulation(
        situation=_one_hh_sit(
            {
                "state_code_str": {"2025": "VI", "2027": "VI"},
                "zip_code": {"2025": "00801", "2026": "00820"},
            }
        )
    )
    assert sim_r79_1.calculate("county_fips", 2027)[0] == "78010"
    assert sim_r79_1.calculate("zip_code", 2027)[0] == "00820"
    assert float(sim_r79_1.calculate("housing_assistance", 2027)[0]) == pytest.approx(
        float(sim_r79_1_ref.calculate("housing_assistance", 2027)[0]), abs=1e-2
    )

    # Round 79 P1 #2: Dataset reconciliation records state-only territory years as
    # inherited outlying slots so post-init 2025 ZIP 00820 updates 2026 and 2027.
    ms_r79_2 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds_yr(2025, state_fips=[78], county_fips=["78030"]),
                _mk_ds_yr(2026, state_fips=[78]),
                _mk_ds_yr(2027, state_fips=[78]),
            ]
        )
    )
    ms_r79_2.set_input("zip_code", 2025, ["00820"])
    ms_r79_2_ref = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds_yr(
                    2025, state_fips=[78], county_fips=["78010"], zip_code=["00820"]
                ),
                _mk_ds_yr(2026, state_fips=[78]),
                _mk_ds_yr(2027, state_fips=[78]),
            ]
        )
    )
    for yr in (2025, 2026, 2027):
        assert ms_r79_2.calculate("county_fips", yr).tolist() == ["78010"]
        assert float(
            ms_r79_2.calculate("housing_assistance", yr).iloc[0]
        ) == pytest.approx(
            float(ms_r79_2_ref.calculate("housing_assistance", yr).iloc[0]), abs=1e-2
        )

    # Round 80 P1 #1: Subsampling remaps _inherited_outlying_substate_slots to retained row indices.
    def _mk_two_hh_ds_yr(yr, cf_vals=None):
        hh_dict = {
            "household_id": [1, 2],
            "household_weight": [0.0, 1.0],
            "bedrooms": [2, 2],
            "state_fips": [48, 78],
        }
        if cf_vals is not None:
            hh_dict["county_fips"] = cf_vals
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 2],
                    "person_family_id": [1, 2],
                    "person_tax_unit_id": [1, 2],
                    "person_spm_unit_id": [1, 2],
                    "person_marital_unit_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [10_000.0, 10_000.0],
                    "pre_subsidy_rent": [40_000.0, 40_000.0],
                }
            ),
            household=pd.DataFrame(hh_dict),
            family=pd.DataFrame({"family_id": [1, 2]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
            spm_unit=pd.DataFrame(
                {
                    "spm_unit_id": [1, 2],
                    "spm_unit_tenure_type": ["RENTER", "RENTER"],
                    "receives_housing_assistance": [True, True],
                }
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_sub_r80 = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_two_hh_ds_yr(2025, cf_vals=["48113", "78030"]),
                _mk_two_hh_ds_yr(2026),
                _mk_two_hh_ds_yr(2027),
            ]
        )
    )
    ms_sub_r80.subsample(1, seed=7, time_period="2025")
    ms_sub_r80.set_input("zip_code", 2025, ["00820"])
    for yr in (2025, 2026, 2027):
        assert ms_sub_r80.calculate("county_fips", yr).tolist() == ["78010"]
        assert ms_sub_r80.calculate("zip_code", yr).tolist() == ["00820"]
        assert float(
            ms_sub_r80.calculate("housing_assistance", yr).iloc[0]
        ) == pytest.approx(
            float(ms_r79_2_ref.calculate("housing_assistance", yr).iloc[0]), abs=1e-2
        )

    # Round 81 P1 #1: set_input("state_fips", 2026, [0]) on a 2026 Manhattan block
    # after 2025 "AE" raises GeographyConflictError instead of reviving stale "AE".
    sim_r81_1 = Simulation(
        situation={
            "people": {
                "a": {"age": {"2026": 35}, "employment_income": {"2026": 100_000}},
            },
            "households": {
                "hh": {
                    "members": ["a"],
                    "state_code_str": {"2025": "AE"},
                    "block_geoid": {"2026": "360610001001000"},
                }
            },
        }
    )
    with pytest.raises(GeographyConflictError):
        sim_r81_1.set_input("state_fips", 2026, [0])
    assert sim_r81_1.calculate("block_geoid", 2026)[0] == "360610001001000"
    assert float(sim_r81_1.calculate("state_income_tax", 2026)[0]) > 4_000.0

    # Round 81 P1 #2: DataFrame export/reload preserves inherited USVI counties as
    # non-explicit so post-reload 2025 ZIP 00820 updates 2026 and 2027.
    ms_r81_2_orig = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_ds_yr(2025, state_fips=[78], county_fips=["78030"]),
                _mk_ds_yr(2026, state_fips=[78]),
                _mk_ds_yr(2027, state_fips=[78]),
            ]
        )
    )
    df_r81_2 = ms_r81_2_orig.to_input_dataframe()
    df_r81_2["person_id__2025"] = [1]
    ms_r81_2_replay = Microsimulation(dataset=df_r81_2)
    ms_r81_2_orig.set_input("zip_code", 2025, ["00820"])
    ms_r81_2_replay.set_input("zip_code", 2025, ["00820"])
    for yr in (2025, 2026, 2027):
        assert ms_r81_2_replay.calculate("county_fips", yr).tolist() == ["78010"]
        assert ms_r81_2_replay.calculate("zip_code", yr).tolist() == ["00820"]
        assert float(
            ms_r81_2_replay.calculate("housing_assistance", yr).iloc[0]
        ) == pytest.approx(
            float(ms_r81_2_orig.calculate("housing_assistance", yr).iloc[0]), abs=1e-2
        )

    # Round 82 P1 #1: Mixed 2-HH USVI DataFrame replay keeps HH 0's inherited 78030
    # county ($14,604) when HH 1 supplies ZIP 00820 in 2026.
    def _mk_r82_two_hh_yr(yr, cf_vals=None, zip_vals=None):
        hh_dict = {
            "household_id": [1, 2],
            "household_weight": [1.0, 1.0],
            "bedrooms": [2, 2],
            "state_fips": [78, 78],
        }
        if cf_vals is not None:
            hh_dict["county_fips"] = cf_vals
        if zip_vals is not None:
            hh_dict["zip_code"] = zip_vals
        return USSingleYearDataset(
            time_period=yr,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 2],
                    "person_family_id": [1, 2],
                    "person_tax_unit_id": [1, 2],
                    "person_spm_unit_id": [1, 2],
                    "person_marital_unit_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [10_000.0, 10_000.0],
                    "pre_subsidy_rent": [40_000.0, 40_000.0],
                }
            ),
            household=pd.DataFrame(hh_dict),
            family=pd.DataFrame({"family_id": [1, 2]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
            spm_unit=pd.DataFrame(
                {
                    "spm_unit_id": [1, 2],
                    "spm_unit_tenure_type": ["RENTER", "RENTER"],
                    "receives_housing_assistance": [True, True],
                }
            ),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_r82_orig = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                _mk_r82_two_hh_yr(2025, cf_vals=["78030", "78030"]),
                _mk_r82_two_hh_yr(2026, zip_vals=["", "00820"]),
                _mk_r82_two_hh_yr(2027),
            ]
        )
    )
    df_r82 = ms_r82_orig.to_input_dataframe()
    df_r82["person_id__2025"] = [1, 2]
    ms_r82_replay = Microsimulation(dataset=df_r82)
    assert ms_r82_replay.calculate("county_fips", 2026).tolist() == ["78030", "78010"]
    assert float(
        ms_r82_replay.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(
        float(ms_r82_orig.calculate("housing_assistance", 2026).iloc[0]), abs=1e-2
    )
    assert float(ms_r82_replay.calculate("housing_assistance", 2026).iloc[0]) > 14_000.0

    # Round 82 P1 #5: reconcile_us_household_frame_for_scoping handles mixed-type
    # household IDs [1, "002"] across years without losing NY household 1.
    from policyengine_us.tools.geography.block_resolver import (
        reconcile_us_household_frame_for_scoping,
    )

    hh_2025_mix = pd.DataFrame(
        {
            "household_id": pd.Series([1, "002"], dtype=object),
            "block_geoid": ["360610001001000", "060371011101000"],
        }
    )
    hh_2026_mix = pd.DataFrame(
        {
            "household_id": pd.Series([1, "002"], dtype=object),
        }
    )
    rec_mix = reconcile_us_household_frame_for_scoping(
        hh_2026_mix,
        2026,
        {"state_fips"},
        multi_year_hh={2025: hh_2025_mix, 2026: hh_2026_mix},
    )
    assert rec_mix["state_fips"].tolist() == [36, 6]

    # Round 83 P1 #1: Microsimulation(dataset=original.to_input_dataframe()) reloads directly
    # without manual person_id__2025 patching and preserves inherited USVI county 78030 ($14,604).
    ms_r83_direct_df = Microsimulation(dataset=ms_r82_orig.to_input_dataframe())
    assert ms_r83_direct_df.calculate("county_fips", 2026).tolist() == [
        "78030",
        "78010",
    ]
    assert float(
        ms_r83_direct_df.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(
        float(ms_r82_orig.calculate("housing_assistance", 2026).iloc[0]), abs=1e-2
    )

    # Round 83 P1 #2: reconcile_us_household_frame_for_scoping keeps distinct ["1", "001"] separate.
    hh_2025_dup_norm = pd.DataFrame(
        {
            "household_id": pd.Series(["1", "001"], dtype=object),
            "block_geoid": ["360610001001000", "060371011101000"],
        }
    )
    hh_2026_dup_norm = pd.DataFrame(
        {
            "household_id": pd.Series(["1", "001"], dtype=object),
        }
    )
    rec_dup_norm = reconcile_us_household_frame_for_scoping(
        hh_2026_dup_norm,
        2026,
        {"state_fips"},
        multi_year_hh={2025: hh_2025_dup_norm, 2026: hh_2026_dup_norm},
    )
    assert rec_dup_norm["state_fips"].tolist() == [36, 6]


def test_round84_us_fixes():
    """Round 84 P1 #1 & #2 regressions."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    # Round 84 P1 #1: DataFrame replay preserves person_id across ALL years (not just 2025)
    # so 2026 wi_cts ($3,300) does not drop to $0 when person_id=[11, 22] and parent_1_id=11.
    def _mk_r84_wi(y: int) -> USSingleYearDataset:
        return USSingleYearDataset(
            time_period=y,
            person=pd.DataFrame(
                {
                    "person_id": [11, 22],
                    "person_household_id": [1, 1],
                    "person_family_id": [1, 1],
                    "person_tax_unit_id": [1, 1],
                    "person_spm_unit_id": [1, 1],
                    "person_marital_unit_id": [1, 2],
                    "age": [40, 8],
                    "is_disabled": [True, False],
                    "meets_ssi_disability_criteria": [True, False],
                    "parent_1_id": [-1, 11],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "county_fips": ["55025"],
                    "household_weight": [1.0],
                }
            ),
            family=pd.DataFrame({"family_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_r84_wi_orig = Microsimulation(
        dataset=USMultiYearDataset(datasets=[_mk_r84_wi(2025), _mk_r84_wi(2026)])
    )
    orig_wi_26 = float(ms_r84_wi_orig.calculate("wi_cts", 2026).sum())
    assert orig_wi_26 == pytest.approx(3_300.0, abs=1.0)
    ms_r84_wi_rep = Microsimulation(dataset=ms_r84_wi_orig.to_input_dataframe())
    assert ms_r84_wi_rep.calculate("person_id", 2026).tolist() == [11, 22]
    assert float(ms_r84_wi_rep.calculate("wi_cts", 2026).sum()) == pytest.approx(
        orig_wi_26, abs=1e-2
    )

    # Round 84 P1 #2: DataFrame replay preserves coarse CT planning region 09190 semantics
    # so housing_assistance remains $23,844 in 2025 & 2026 instead of jumping to town FMR.
    def _mk_r84_ct(y: int) -> USSingleYearDataset:
        return USSingleYearDataset(
            time_period=y,
            person=pd.DataFrame(
                {
                    "person_id": [1],
                    "person_household_id": [1],
                    "person_family_id": [1],
                    "person_tax_unit_id": [1],
                    "person_spm_unit_id": [1],
                    "person_marital_unit_id": [1],
                    "age": [35],
                    "employment_income": [10_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "county_fips": ["09190"],
                    "bedrooms": [2],
                    "pre_subsidy_rent": [40_000.0],
                    "receives_housing_assistance": [True],
                    "household_weight": [1.0],
                }
            ),
            family=pd.DataFrame({"family_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        )

    ms_r84_ct_orig = Microsimulation(
        dataset=USMultiYearDataset(datasets=[_mk_r84_ct(2025), _mk_r84_ct(2026)])
    )
    orig_ct_25 = float(ms_r84_ct_orig.calculate("housing_assistance", 2025).iloc[0])
    orig_ct_26 = float(ms_r84_ct_orig.calculate("housing_assistance", 2026).iloc[0])
    assert orig_ct_25 == pytest.approx(23_844.0, abs=1.0)
    assert orig_ct_26 == pytest.approx(23_844.0, abs=1.0)
    ms_r84_ct_rep = Microsimulation(dataset=ms_r84_ct_orig.to_input_dataframe())
    assert float(
        ms_r84_ct_rep.calculate("housing_assistance", 2025).iloc[0]
    ) == pytest.approx(orig_ct_25, abs=1e-2)
    assert float(
        ms_r84_ct_rep.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(orig_ct_26, abs=1e-2)


def test_round85_us_fixes():
    """Round 85 P1 #1, #2, #3 regressions."""
    import pandas as pd
    from policyengine_us.data import USMultiYearDataset, USSingleYearDataset

    # Round 85 P1 #1: Branch replay exports branch-specific person_id=[33, 44]
    # alongside branch parent_1_id=[-1, 33], preserving 2026 wi_cts ($3,300).
    def _mk_r85_wi(y: int) -> USSingleYearDataset:
        return USSingleYearDataset(
            time_period=y,
            person=pd.DataFrame(
                {
                    "person_id": [11, 22],
                    "person_household_id": [1, 1],
                    "person_family_id": [1, 1],
                    "person_tax_unit_id": [1, 1],
                    "person_spm_unit_id": [1, 1],
                    "person_marital_unit_id": [1, 2],
                    "age": [40, 8],
                    "is_disabled": [True, False],
                    "meets_ssi_disability_criteria": [True, False],
                    "parent_1_id": [-1, 11],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1],
                    "county_fips": ["55025"],
                    "household_weight": [1.0],
                }
            ),
            family=pd.DataFrame({"family_id": [1]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_wi = Microsimulation(
        dataset=USMultiYearDataset(datasets=[_mk_r85_wi(2025), _mk_r85_wi(2026)])
    )
    alt = ms_wi.get_branch("alt")
    alt.set_input("person_id", 2026, [33, 44])
    alt.set_input("parent_1_id", 2026, [-1, 33])
    alt_rep = Microsimulation(dataset=alt.to_input_dataframe())
    assert alt_rep.calculate("person_id", 2026).tolist() == [33, 44]
    assert float(alt_rep.calculate("wi_cts", 2026).sum()) == pytest.approx(
        3_300.0, abs=1.0
    )

    # Round 85 P1 #2: Blank tract_geoid column patched onto coarse CT row is stripped
    # on to_input_dataframe() export so replay keeps county FMR ($23,844).
    def _mk_r85_ct_tract(y: int) -> USSingleYearDataset:
        return USSingleYearDataset(
            time_period=y,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 2],
                    "person_family_id": [1, 2],
                    "person_tax_unit_id": [1, 2],
                    "person_spm_unit_id": [1, 2],
                    "person_marital_unit_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [10_000.0, 10_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "county_fips": ["09190", "06037"],
                    "tract_geoid": ["", ""],
                    "bedrooms": [2, 2],
                    "pre_subsidy_rent": [40_000.0, 40_000.0],
                    "receives_housing_assistance": [True, True],
                    "household_weight": [1.0, 1.0],
                }
            ),
            family=pd.DataFrame({"family_id": [1, 2]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_ct_tr = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[_mk_r85_ct_tract(2025), _mk_r85_ct_tract(2026)]
        )
    )
    ms_ct_tr_rep = Microsimulation(dataset=ms_ct_tr.to_input_dataframe())
    assert float(
        ms_ct_tr_rep.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 85 P1 #3: Subsampling remaps _coarse_geo_constraints so the retained
    # 09190 household does not inherit discarded row 0's 09130 county constraint.
    def _mk_r85_ct_sub(y: int) -> USSingleYearDataset:
        return USSingleYearDataset(
            time_period=y,
            person=pd.DataFrame(
                {
                    "person_id": [1, 2],
                    "person_household_id": [1, 2],
                    "person_family_id": [1, 2],
                    "person_tax_unit_id": [1, 2],
                    "person_spm_unit_id": [1, 2],
                    "person_marital_unit_id": [1, 2],
                    "age": [35, 35],
                    "employment_income": [10_000.0, 10_000.0],
                }
            ),
            household=pd.DataFrame(
                {
                    "household_id": [1, 2],
                    "county_fips": ["09130", "09190"],
                    "bedrooms": [2, 2],
                    "pre_subsidy_rent": [40_000.0, 40_000.0],
                    "receives_housing_assistance": [True, True],
                    "household_weight": [0.0, 1.0],
                }
            ),
            family=pd.DataFrame({"family_id": [1, 2]}),
            tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
            spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
            marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        )

    ms_ct_sub = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[_mk_r85_ct_sub(2025), _mk_r85_ct_sub(2026)]
        )
    )
    ms_ct_sub.subsample(n=1, time_period=2026)
    ms_ct_sub_rep = Microsimulation(dataset=ms_ct_sub.to_input_dataframe())
    assert float(
        ms_ct_sub_rep.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(23_844.0, abs=1.0)

    # Round 86 #1: Branch setting ONLY person_id for 2026 (no other 2026 column)
    # still exports person_id__2026 and preserves 2026 wi_cts on replay.
    alt_only_pid = Microsimulation(
        dataset=USMultiYearDataset(datasets=[_mk_r85_wi(2025)])
    ).get_branch("alt")
    alt_only_pid.set_input("person_id", 2026, [11, 22])
    alt_only_pid_orig = float(alt_only_pid.calculate("wi_cts", 2026).sum())
    alt_only_pid_rep = Microsimulation(dataset=alt_only_pid.to_input_dataframe())
    assert alt_only_pid_rep.calculate("person_id", 2026).tolist() == [11, 22]
    assert float(alt_only_pid_rep.calculate("wi_cts", 2026).sum()) == pytest.approx(
        alt_only_pid_orig, abs=1e-2
    )

    # Round 86 #2: DataFrame-loaded simulation without household_id__* columns still
    # remaps _coarse_geo_slots & _coarse_geo_constraints across subsample() + replay.
    full_ct_df = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[_mk_r85_ct_sub(2025), _mk_r85_ct_sub(2026)]
        )
    ).to_input_dataframe()
    noid_df = full_ct_df.drop(
        columns=[c for c in full_ct_df.columns if c.startswith("household_id__")]
    )
    ms_noid = Microsimulation(dataset=noid_df)
    ms_noid.subsample(n=1, time_period=2026)
    assert float(
        ms_noid.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(23_844.0, abs=1.0)
    ms_noid_rep = Microsimulation(dataset=ms_noid.to_input_dataframe())
    assert float(
        ms_noid_rep.calculate("housing_assistance", 2026).iloc[0]
    ) == pytest.approx(23_844.0, abs=1.0)
