"""Multi-branch reform and parameter-contract tests for Medicaid ESI secondary-payer pricing.

Single-household pairwise, default-input, exclusion, and federal/state FMAP split
cases live in ``policyengine_us/tests/policy/baseline/gov/hhs/medicaid/costs/medicaid_cost_if_enrolled.yaml``;
stored-input weight-linearity and chunked Microsimulation compatibility live in
``policyengine_us/tests/microsimulation/test_medicaid_esi_microsim.py``.

Why Python here: exercises behavior YAML cannot represent—parameter metadata/horizon
and input-leaf inspection, multi-branch reforms (SSI pathway reclassification under
#8497, ``esi_cost_multiplier`` sensitivity overrides, and ``is_over_dataset`` FPL
expansion with frozen relative indices across constructor and named ``get_branch``
reforms).
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system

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


def test_esi_cost_multiplier_parameter_contract_and_has_esi_leaf():
    """esi_cost_multiplier defaults to 0.22 across 2013-2100 with unit /1 and
    canonical statutory references, and has_esi remains a False-default leaf."""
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

    var = system.variables["has_esi"]
    assert var.default_value is False
    assert len(var.formulas) == 0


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


def test_dataset_mode_fpl_expansion_freezes_cell_mean_and_prices_new_esi_adult():
    """In dataset mode, expanding Medicaid adult FPL eligibility freezes the
    baseline cell mean (200) so an entrant with raw index 400 receives frozen
    relative index 2.0 (not 1.5) and secondary-payer cost base * 2.0 * 0.22
    while incumbents stay invariant across constructor and named branches (#8669)."""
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
            # Moderate-income adult with ESI and raw index 400 (distinct from the
            # incumbents' mean of 200 so recalculating the cell mean on reform
            # would yield [0.375, 1.125, 1.5] instead of frozen [0.5, 1.5, 2.0]).
            "newly_eligible_esi": {
                "age": {year: 40},
                "employment_income": {year: 35_000},
                "has_esi": {year: True},
                "medicaid_slcsp_cost_index": {year: 400.0},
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

    # 1. Constructor reform branch.
    ref_ctor = Simulation(situation=situation, reform=fpl_expansion)
    ref_ctor.is_over_dataset = True
    ref_ctor.baseline.is_over_dataset = True

    base = ref_ctor.baseline
    assert list(base.calculate("medicaid_enrolled", year)) == [True, True, False]
    assert list(ref_ctor.calculate("medicaid_enrolled", year)) == [True, True, True]

    # Baseline cell mean over positive enrolled indices: (100 + 300) / 2 = 200.
    # Frozen relative indices are [0.5, 1.5, 2.0].
    base_rel = base.calculate("medicaid_slcsp_relative_cost_index", year)
    ref_rel = ref_ctor.calculate("medicaid_slcsp_relative_cost_index", year)
    np.testing.assert_allclose(base_rel, [0.5, 1.5, 2.0], rtol=1e-6)
    np.testing.assert_allclose(ref_rel, [0.5, 1.5, 2.0], rtol=1e-12)

    nj_adult = float(PER_ENROLLEE.new_adult.NJ("2026-01-01"))
    base_cost = base.calculate("medicaid_cost", year)
    ref_cost = ref_ctor.calculate("medicaid_cost", year)

    np.testing.assert_allclose(
        base_cost,
        [nj_adult * 0.5 * 1.0, nj_adult * 1.5 * 0.22, 0.0],
        rtol=1e-6,
    )
    # Existing enrollees stay 100% invariant; entrant gets frozen 2.0 * 0.22.
    np.testing.assert_allclose(ref_cost[:2], base_cost[:2], rtol=1e-12)
    assert ref_cost[2] == pytest.approx(nj_adult * 2.0 * 0.22, rel=1e-6)

    # 2. Named get_branch(..., clone_system=True) verification.
    named_base = Simulation(situation=situation)
    named_base.is_over_dataset = True
    named_branch = named_base.get_branch("expansion", clone_system=True)
    named_branch.apply_reform(fpl_expansion)
    np.testing.assert_allclose(
        named_branch.calculate("medicaid_slcsp_relative_cost_index", year),
        [0.5, 1.5, 2.0],
        rtol=1e-12,
    )
    np.testing.assert_allclose(
        named_branch.calculate("medicaid_cost", year), ref_cost, rtol=1e-12
    )
