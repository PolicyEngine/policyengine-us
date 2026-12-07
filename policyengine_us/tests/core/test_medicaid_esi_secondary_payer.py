"""Medicaid Third-Party Liability (TPL) employer-sponsored insurance secondary-payer pricing.

Tests the PR M3 Medicaid ESI secondary-payer multiplier (42 U.S.C. 1396a(a)(25),
42 CFR 433.139(b)(1), 42 U.S.C. 1396e; completing #10778):

- Parameter contract: ``calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier``
  resolves to ``0.22`` across 2013-2100 with unit ``/1`` and verified statutory/empirical
  references; ``has_esi`` remains a bare input leaf (default ``False``, zero circular
  dependencies with Medicaid variables).
- Pairwise primary vs. ESI secondary valuation across all acute non-Medicare groups
  (child, parent/pregnant adult, childless adult, non-Medicare disabled, non-Medicare
  aged), propagating proportionately to ``medicaid_cost``, ``medicaid``,
  ``medicaid_federal_cost``, and ``medicaid_state_cost``.
- Statutory exclusion guards:
  - Non-Medicare institutional ``LTSS`` (both ``is_in_medicaid_facility`` and
    ``receives_medicaid_long_term_care_services``) and non-Medicare ``HCBS_LTSS`` stay
    at ``1.0x`` even when ``has_esi=True`` (testing ``~is_any_ltss`` independently of
    ``~medicare_enrolled``).
  - Non-LTSS Medicare-Medicaid duals (65+ and under-65 24-month SSDI) stay at ``1.0x``
    Medicare wraparound even when ``has_esi=True`` (never double-discounted).
  - Pathway-invariance (#8497) and household isolation (#10835) hold with ``has_esi=True``.
- Reform sensitivity: overriding
  ``calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier`` (e.g. to ``0.50``
  blended crowd-out or ``1.0`` legacy) scales ``has_esi=True`` acute non-Medicare
  enrollees cleanly while leaving ``has_esi=False``, ``LTSS``/``HCBS_LTSS``, and
  ``MEDICARE_DUAL_NON_LTSS`` enrollees completely invariant.
- Dataset-mode (#8669) reform expansion, frozen baseline relative index, stored-input
  weight-linearity, and ``calculate_chunked`` exactness with mixed ``has_esi`` cohorts.

Why Python: exercises multi-branch parameter reforms (multiplier overrides and FPL
eligibility expansion), ``is_over_dataset`` population normalization, frozen baseline
indices across constructor and named ``get_branch`` reforms, Populace weight-linearity,
and ``calculate_chunked`` integration that single-household YAML tests cannot represent.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from policyengine_core.reforms import Reform

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.system import system
from policyengine_us.tools.calculate_chunked import calculate_chunked

PARAMETERS = system.parameters
PER_ENROLLEE = PARAMETERS.calibration.gov.hhs.medicaid.per_enrollee
ESI_MULTIPLIER_PATH = (
    Path(__file__).parents[2]
    / "parameters/calibration/gov/hhs/medicaid/secondary_payer/esi_cost_multiplier.yaml"
)


def _single_household_situation(people: dict, state: str = "NJ", year: int = 2026):
    names = list(people.keys())
    return {
        "people": people,
        "tax_units": {f"tu_{name}": {"members": [name]} for name in names},
        "families": {f"fam_{name}": {"members": [name]} for name in names},
        "spm_units": {f"spm_{name}": {"members": [name]} for name in names},
        "households": {
            "household": {
                "members": names,
                "state_code": {year: state},
            }
        },
    }


# --- 1. Parameter metadata & variable-graph integrity ---


def test_esi_cost_multiplier_parameter_contract_and_horizon():
    """esi_cost_multiplier defaults to 0.22 across 2013-2100 with unit /1 and
    canonical statutory/empirical metadata references."""
    raw = yaml.safe_load(ESI_MULTIPLIER_PATH.read_text(encoding="utf-8"))
    assert raw["metadata"]["unit"] == "/1"
    hrefs = {entry["href"] for entry in raw["metadata"]["reference"]}
    assert "https://www.law.cornell.edu/uscode/text/42/1396a#a_25" in hrefs
    assert (
        "https://www.ecfr.gov/current/title-42/section-433.139#p-433.139(b)(1)" in hrefs
    )
    assert "https://www.law.cornell.edu/uscode/text/42/1396e" in hrefs

    param = PARAMETERS.calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier
    for year in (2013, 2020, 2023, 2026, 2035, 2100):
        assert float(param(f"{year}-01-01")) == pytest.approx(0.22, rel=1e-12)


def test_has_esi_is_bare_false_default_input_with_no_medicaid_dependency():
    """has_esi must stay an input leaf defaulting to False so existing
    households without has_esi remain unchanged and zero dependency cycles exist."""
    var = system.variables["has_esi"]
    assert var.default_value is False
    assert len(var.formulas) == 0


# --- 2. Pairwise TPL scaling & downstream propagation ---


def test_pairwise_nj_groups_scale_by_esi_multiplier_and_propagate_to_fmap_splits():
    """Two identical NJ enrollees differing only in has_esi receive 1.0x vs 0.22x
    across all acute non-Medicare groups, propagating cleanly to medicaid_cost,
    medicaid, medicaid_federal_cost, and medicaid_state_cost."""
    year = 2026
    base_profiles = {
        "child": {"age": {year: 10}, "is_medicaid_eligible": {year: True}},
        "parent": {
            "age": {year: 35},
            "is_parent": {year: True},
            "is_medicaid_eligible": {year: True},
        },
        "adult": {"age": {year: 40}, "is_medicaid_eligible": {year: True}},
        "disabled_17": {
            "age": {year: 17},
            "meets_ssi_disability_criteria": {year: True},
            "is_medicaid_eligible": {year: True},
        },
        "aged_non_medicare": {
            "age": {year: 70},
            "immigration_status_str": {year: "LEGAL_PERMANENT_RESIDENT"},
            "years_since_us_entry": {year: 2},
            "medicare_quarters_of_coverage": {year: 0},
            "is_medicaid_eligible": {year: True},
        },
    }
    people = {}
    for name, attrs in base_profiles.items():
        people[f"{name}_no_esi"] = {**attrs, "has_esi": {year: False}}
        people[f"{name}_with_esi"] = {**attrs, "has_esi": {year: True}}

    sim = Simulation(
        situation=_single_household_situation(people, state="NJ", year=year)
    )
    cost_if_enrolled = sim.calculate("medicaid_cost_if_enrolled", year)
    cost = sim.calculate("medicaid_cost", year)
    benefit = sim.calculate("medicaid", year)
    fed_cost = sim.calculate("medicaid_federal_cost", year)
    state_cost = sim.calculate("medicaid_state_cost", year)

    for idx in range(0, len(people), 2):
        assert cost_if_enrolled[idx] > 0
        assert cost_if_enrolled[idx + 1] == pytest.approx(
            cost_if_enrolled[idx] * 0.22, rel=1e-6
        )
        assert cost[idx + 1] == pytest.approx(cost[idx] * 0.22, rel=1e-6)
        assert benefit[idx + 1] == pytest.approx(benefit[idx] * 0.22, rel=1e-6)
        assert fed_cost[idx + 1] == pytest.approx(fed_cost[idx] * 0.22, rel=1e-6)
        assert state_cost[idx + 1] == pytest.approx(state_cost[idx] * 0.22, rel=1e-6)
        assert fed_cost[idx + 1] + state_cost[idx + 1] == pytest.approx(
            cost[idx + 1], rel=1e-6
        )


def test_omitted_has_esi_matches_explicit_false_exactly():
    """Omitting has_esi produces identical Medicaid cost to explicit has_esi=False."""
    year = 2026
    people = {
        "omitted": {"age": {year: 40}, "is_medicaid_eligible": {year: True}},
        "explicit_false": {
            "age": {year: 40},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: False},
        },
    }
    sim = Simulation(
        situation=_single_household_situation(people, state="NJ", year=year)
    )
    costs = sim.calculate("medicaid_cost_if_enrolled", year)
    assert costs[0] == pytest.approx(costs[1], rel=1e-12)


# --- 3. Statutory exclusion guards (LTSS, HCBS_LTSS, Medicare duals) & #8497/#10835 ---


def test_ltss_hcbs_and_medicare_duals_are_excluded_from_esi_discount():
    """Non-Medicare LTSS/HCBS_LTSS (independently exercising ~is_any_ltss) and
    Medicare duals (65+ and <65 SSDI) must stay at 1.0x when has_esi=True."""
    year = 2026
    excluded_profiles = {
        # Non-Medicare institutional LTSS via facility stay.
        "inst_facility_40": {
            "age": {year: 40},
            "is_disabled": {year: True},
            "is_in_medicaid_facility": {f"{year}-01": True},
            "is_medicaid_eligible": {year: True},
        },
        # Non-Medicare institutional LTSS via annual LTC receipt.
        "inst_receipt_40": {
            "age": {year: 40},
            "is_disabled": {year: True},
            "receives_medicaid_long_term_care_services": {year: True},
            "is_medicaid_eligible": {year: True},
        },
        # Non-Medicare HCBS LTSS.
        "hcbs_40": {
            "age": {year: 40},
            "is_disabled": {year: True},
            "receives_medicaid_long_term_care_services": {year: True},
            "medicaid_ltss_setting": {f"{year}-01": "HCBS"},
            "is_medicaid_eligible": {year: True},
        },
        # Age-65+ non-LTSS Medicare dual.
        "senior_dual_70": {
            "age": {year: 70},
            "is_medicaid_eligible": {year: True},
        },
        # Under-65 24-month SSDI non-LTSS Medicare dual.
        "ssdi_dual_45": {
            "age": {year: 45},
            "is_disabled": {year: True},
            "social_security_disability": {year: 18_000},
            "months_receiving_social_security_disability": {year: 30},
            "is_medicaid_eligible": {year: True},
        },
    }
    people = {}
    for name, attrs in excluded_profiles.items():
        people[f"{name}_no_esi"] = {**attrs, "has_esi": {year: False}}
        people[f"{name}_with_esi"] = {**attrs, "has_esi": {year: True}}

    sim = Simulation(
        situation=_single_household_situation(people, state="NJ", year=year)
    )
    groups = sim.calculate("medicaid_cost_group", year, decode_enums=True)
    medicare = sim.calculate("medicare_enrolled", year)
    costs = sim.calculate("medicaid_cost_if_enrolled", year)

    # Confirm non-Medicare LTSS cases really have medicare_enrolled == False so
    # this test genuinely verifies the ~is_any_ltss guard independently.
    assert not medicare[0] and groups[0] == "LTSS"
    assert not medicare[2] and groups[2] == "LTSS"
    assert not medicare[4] and groups[4] == "HCBS_LTSS"
    assert medicare[6] and groups[6] == "AGED"
    assert medicare[8] and groups[8] == "DISABLED"

    for idx in range(0, len(people), 2):
        assert costs[idx] > 0
        assert costs[idx + 1] == pytest.approx(costs[idx], rel=1e-12)


def test_pathway_invariance_preserved_for_esi_enrollee():
    """#8497 invariance: reclassifying an already-enrolled disabled adult with
    has_esi=True from ADULT to SSI_RECIPIENT via an SSI asset-limit reform
    changes medicaid_cost by $0.00."""
    year = 2026
    situation = {
        "people": {
            "person": {
                "age": {year: 45},
                "meets_ssi_disability_criteria": {year: True},
                "employment_income": {year: 0},
                "ssi_countable_resources": {year: 5_000},
                "takes_up_medicaid_if_eligible": {year: True},
                "takes_up_ssi_if_eligible": {year: True},
                "has_esi": {year: True},
            }
        },
        "households": {"hh": {"members": ["person"], "state_code": {year: "NC"}}},
    }
    ssi_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.eligibility.resources.limit.individual": {
                "2026-01-01.2026-12-31": 10_000
            }
        },
        country_id="us",
    )
    base = Simulation(situation=situation)
    ref = Simulation(situation=situation, reform=ssi_reform)

    assert (
        str(base.calculate("medicaid_category", year, decode_enums=True)[0]) == "ADULT"
    )
    assert (
        str(ref.calculate("medicaid_category", year, decode_enums=True)[0])
        == "SSI_RECIPIENT"
    )
    assert float(base.calculate("medicaid_cost", year)[0]) == pytest.approx(
        float(ref.calculate("medicaid_cost", year)[0]), abs=1e-9
    )
    expected = (
        float(PER_ENROLLEE.disabled.NC("2026-01-01"))
        * float(PER_ENROLLEE.disabled_non_institutional_factor("2026-01-01"))
        * 0.22
    )
    assert float(base.calculate("medicaid_cost", year)[0]) == pytest.approx(
        expected, rel=1e-6
    )


def test_household_isolation_preserved_with_mixed_esi_members():
    """#10835 isolation: adding an ESI-covered or non-ESI member to a household
    does not alter any other member's medicaid_cost_if_enrolled."""
    year = 2026
    lone_no_esi = Simulation(
        situation=_single_household_situation(
            {"adult": {"age": {year: 40}, "has_esi": {year: False}}},
            state="NJ",
            year=year,
        )
    )
    lone_with_esi = Simulation(
        situation=_single_household_situation(
            {"adult": {"age": {year: 40}, "has_esi": {year: True}}},
            state="NJ",
            year=year,
        )
    )
    mixed = Simulation(
        situation=_single_household_situation(
            {
                "adult_no_esi": {"age": {year: 40}, "has_esi": {year: False}},
                "adult_with_esi": {"age": {year: 40}, "has_esi": {year: True}},
            },
            state="NJ",
            year=year,
        )
    )
    mixed_costs = mixed.calculate("medicaid_cost_if_enrolled", year)
    assert mixed_costs[0] == pytest.approx(
        lone_no_esi.calculate("medicaid_cost_if_enrolled", year)[0], rel=1e-12
    )
    assert mixed_costs[1] == pytest.approx(
        lone_with_esi.calculate("medicaid_cost_if_enrolled", year)[0], rel=1e-12
    )


# --- 4. Reform sensitivity on esi_cost_multiplier ---


@pytest.mark.parametrize("override_multiplier", [0.50, 1.0])
def test_esi_multiplier_reform_override_scales_only_eligible_esi_enrollees(
    override_multiplier,
):
    """Overriding calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier
    scales acute non-Medicare has_esi=True enrollees without altering has_esi=False,
    LTSS/HCBS_LTSS, or MEDICARE_DUAL_NON_LTSS enrollees."""
    year = 2026
    people = {
        "adult_no_esi": {
            "age": {year: 40},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: False},
        },
        "adult_esi": {
            "age": {year: 40},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: True},
        },
        "child_esi": {
            "age": {year: 10},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: True},
        },
        "senior_dual_esi": {
            "age": {year: 70},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: True},
        },
        "hcbs_ltss_esi": {
            "age": {year: 40},
            "is_disabled": {year: True},
            "receives_medicaid_long_term_care_services": {year: True},
            "medicaid_ltss_setting": {f"{year}-01": "HCBS"},
            "is_medicaid_eligible": {year: True},
            "has_esi": {year: True},
        },
    }
    situation = _single_household_situation(people, state="NJ", year=year)
    reform = Reform.from_dict(
        {
            "calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier": {
                "2026-01-01.2100-12-31": override_multiplier
            }
        },
        country_id="us",
    )
    base = Simulation(situation=situation)
    ref = Simulation(situation=situation, reform=reform)

    base_costs = base.calculate("medicaid_cost_if_enrolled", year)
    ref_costs = ref.calculate("medicaid_cost_if_enrolled", year)

    # Unchanged: adult_no_esi, senior_dual_esi, hcbs_ltss_esi.
    assert ref_costs[0] == pytest.approx(base_costs[0], rel=1e-12)
    assert ref_costs[3] == pytest.approx(base_costs[3], rel=1e-12)
    assert ref_costs[4] == pytest.approx(base_costs[4], rel=1e-12)

    # Scaled by override_multiplier / 0.22: adult_esi and child_esi.
    assert ref_costs[1] == pytest.approx(base_costs[0] * override_multiplier, rel=1e-6)
    assert ref_costs[2] == pytest.approx(
        base_costs[2] * (override_multiplier / 0.22), rel=1e-6
    )


# --- 5. Dataset mode (#8669): reform expansion, linearity, & calculate_chunked ---


def test_dataset_mode_fpl_expansion_prices_new_esi_adult_at_secondary_cost_and_keeps_existing_invariant():
    """In dataset mode, expanding Medicaid adult FPL eligibility adds a newly
    eligible has_esi=True adult at base * frozen_relative_index * 0.22 while
    existing enrollees' costs remain strictly unchanged (#8669)."""
    year = 2026
    situation = {
        "people": {
            # Existing enrolled adult without ESI (low income, eligible at baseline).
            "existing_no_esi": {
                "age": {year: 30},
                "employment_income": {year: 10_000},
                "has_esi": {year: False},
                "medicaid_slcsp_cost_index": {year: 100.0},
            },
            # Existing enrolled adult with ESI (low income, eligible at baseline).
            "existing_with_esi": {
                "age": {year: 50},
                "employment_income": {year: 10_000},
                "has_esi": {year: True},
                "medicaid_slcsp_cost_index": {year: 300.0},
            },
            # Moderate-income adult with ESI: ineligible at baseline (138% FPL),
            # newly eligible under a 300% FPL expansion reform.
            "newly_eligible_esi": {
                "age": {year: 40},
                "employment_income": {year: 35_000},
                "has_esi": {year: True},
                "medicaid_slcsp_cost_index": {year: 200.0},
            },
        },
        "tax_units": {
            "tu1": {"members": ["existing_no_esi"]},
            "tu2": {"members": ["existing_with_esi"]},
            "tu3": {"members": ["newly_eligible_esi"]},
        },
        "families": {
            "f1": {"members": ["existing_no_esi"]},
            "f2": {"members": ["existing_with_esi"]},
            "f3": {"members": ["newly_eligible_esi"]},
        },
        "spm_units": {
            "s1": {"members": ["existing_no_esi"]},
            "s2": {"members": ["existing_with_esi"]},
            "s3": {"members": ["newly_eligible_esi"]},
        },
        "households": {
            "h1": {
                "members": ["existing_no_esi"],
                "state_code": {year: "NJ"},
                "household_weight": {year: 100.0},
            },
            "h2": {
                "members": ["existing_with_esi"],
                "state_code": {year: "NJ"},
                "household_weight": {year: 100.0},
            },
            "h3": {
                "members": ["newly_eligible_esi"],
                "state_code": {year: "NJ"},
                "household_weight": {year: 100.0},
            },
        },
    }
    fpl_expansion = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.categories.adult.income_limit.NJ": {
                "2026-01-01.2100-12-31": 3.0
            }
        },
        country_id="us",
    )

    # Test both constructor reform and named get_branch(..., clone_system=True).
    ref_ctor = Simulation(situation=situation, reform=fpl_expansion)
    ref_ctor.is_over_dataset = True
    ref_ctor.baseline.is_over_dataset = True

    base = ref_ctor.baseline
    base_enrolled = base.calculate("medicaid_enrolled", year)
    ref_enrolled = ref_ctor.calculate("medicaid_enrolled", year)
    assert list(base_enrolled) == [True, True, False]
    assert list(ref_enrolled) == [True, True, True]

    # Baseline cell mean over positive enrolled indices: (100 + 300) / 2 = 200.
    # Relative indices are [0.5, 1.5, 1.0], frozen identically on reform branch.
    base_rel = base.calculate("medicaid_slcsp_relative_cost_index", year)
    ref_rel = ref_ctor.calculate("medicaid_slcsp_relative_cost_index", year)
    np.testing.assert_allclose(base_rel, [0.5, 1.5, 1.0], rtol=1e-6)
    np.testing.assert_allclose(ref_rel, base_rel, rtol=1e-12)

    nj_adult = float(PER_ENROLLEE.new_adult.NJ("2026-01-01"))
    base_cost = base.calculate("medicaid_cost", year)
    ref_cost = ref_ctor.calculate("medicaid_cost", year)

    np.testing.assert_allclose(
        base_cost,
        [nj_adult * 0.5 * 1.0, nj_adult * 1.5 * 0.22, 0.0],
        rtol=1e-6,
    )
    # Existing enrollees stay 100% invariant; newly eligible ESI adult adds 0.22x.
    np.testing.assert_allclose(ref_cost[:2], base_cost[:2], rtol=1e-12)
    assert ref_cost[2] == pytest.approx(nj_adult * 1.0 * 0.22, rel=1e-6)

    # Named branch verification.
    named_base = Simulation(situation=situation)
    named_base.is_over_dataset = True
    named_branch = named_base.get_branch("expansion", clone_system=True)
    named_branch.apply_reform(fpl_expansion)
    np.testing.assert_allclose(
        named_branch.calculate("medicaid_cost", year), ref_cost, rtol=1e-12
    )


def test_stored_relative_index_preserves_weight_linearity_and_chunked_exactness_with_esi():
    """Storing medicaid_slcsp_relative_cost_index keeps medicaid_cost strictly
    linear in household weights (#8669) and exact under calculate_chunked across
    mixed has_esi=True/False households."""
    year = 2026
    base_dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4],
                "person_household_id": [1, 2, 3, 4],
                "person_tax_unit_id": [1, 2, 3, 4],
                "person_family_id": [1, 2, 3, 4],
                "person_spm_unit_id": [1, 2, 3, 4],
                "person_marital_unit_id": [1, 2, 3, 4],
                "age": [30, 50, 10, 70],
                "is_medicaid_eligible": [True, True, True, True],
                "takes_up_medicaid_if_eligible": [True, True, True, True],
                "has_esi": [False, True, True, True],
                "medicaid_slcsp_cost_index": [100.0, 300.0, 150.0, 400.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3, 4],
                "household_weight": [100.0, 100.0, 100.0, 100.0],
                "state_fips": [34, 34, 34, 34],  # NJ
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2, 3, 4]}),
        family=pd.DataFrame({"family_id": [1, 2, 3, 4]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2, 3, 4]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2, 3, 4]}),
        time_period=year,
    )
    full_sim = Microsimulation(dataset=base_dataset)
    stored_rel = np.asarray(
        full_sim.calculate(
            "medicaid_slcsp_relative_cost_index", year, use_weights=False
        )
    )
    expected_full_cost = np.asarray(
        full_sim.calculate("medicaid_cost", year, use_weights=False)
    )
    expected_full_sum = float(full_sim.calculate("medicaid_cost", year).sum())

    # Attach precomputed medicaid_slcsp_relative_cost_index as a stored input.
    person_with_rel = base_dataset.person.copy()
    person_with_rel["medicaid_slcsp_relative_cost_index"] = stored_rel
    stored_dataset = USSingleYearDataset(
        person=person_with_rel,
        household=base_dataset.household.copy(),
        tax_unit=base_dataset.tax_unit.copy(),
        family=base_dataset.family.copy(),
        spm_unit=base_dataset.spm_unit.copy(),
        marital_unit=base_dataset.marital_unit.copy(),
        time_period=year,
    )

    # 1. Exact agreement under calculate_chunked (2 chunks across 4 households).
    chunked = calculate_chunked(
        lambda chunk: Microsimulation(dataset=chunk),
        ["medicaid_cost"],
        year,
        2,
        dataset=stored_dataset,
    )
    np.testing.assert_allclose(
        chunked.entities["person"]["medicaid_cost"].to_numpy(),
        expected_full_cost,
        rtol=1e-12,
    )
    assert chunked.weighted_sums["medicaid_cost"] == pytest.approx(
        expected_full_sum, rel=1e-12
    )

    # 2. Strict linearity in Populace household weights (reweighting leaves
    # per-person medicaid_cost unchanged and scales total linearly).
    reweighted_hh = base_dataset.household.copy()
    new_weights = np.array([250.0, 50.0, 400.0, 75.0])
    reweighted_hh["household_weight"] = new_weights
    reweighted_dataset = USSingleYearDataset(
        person=person_with_rel.copy(),
        household=reweighted_hh,
        tax_unit=base_dataset.tax_unit.copy(),
        family=base_dataset.family.copy(),
        spm_unit=base_dataset.spm_unit.copy(),
        marital_unit=base_dataset.marital_unit.copy(),
        time_period=year,
    )
    reweighted_sim = Microsimulation(dataset=reweighted_dataset)
    reweighted_cost = np.asarray(
        reweighted_sim.calculate("medicaid_cost", year, use_weights=False)
    )
    np.testing.assert_allclose(reweighted_cost, expected_full_cost, rtol=1e-12)
    assert float(
        reweighted_sim.calculate("medicaid_cost", year).sum()
    ) == pytest.approx(float(np.dot(new_weights, expected_full_cost)), rel=1e-12)
