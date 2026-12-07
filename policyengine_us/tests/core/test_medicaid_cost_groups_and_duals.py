"""Policy-invariant Medicaid cost groups, MACPAC FY 2023 state anchors, and dual valuation.

Tests the PR M2 Medicaid cost architecture (advancing #10778 and resolving #8497,
while preserving #8669 stored-denominator Populace linearity and #10835 household
isolation):

- Exact transcription and completeness of MACPAC MACStats FY 2023 Exhibit 22
  full-benefit FYE per-enrollee tables across all 51 jurisdictions plus national
  benchmarks, and MedPAC-MACPAC non-institutional / non-LTSS dual / institutional
  LTSS parameters.
- Backward (2013-2022) and forward (2024-2100) projection of
  ``calibration.gov.hhs.medicaid.per_enrollee`` in ``extend_medicaid_per_enrollee``,
  preserving authored/mid-year overrides and atomic validation guards.
- Policy-invariance (#8497): reclassifying an already-enrolled disabled adult
  across legal Medicaid pathways (e.g., ``ADULT`` -> ``SSI_RECIPIENT`` via an
  SSI asset-limit reform) changes ``medicaid_cost`` by exactly $0.00.
- Eligibility-group & dual differentiation (#10778): children, parents/pregnant
  adults, childless adults, non-Medicare disabled enrollees (including a 17-year-old
  SSI child), community non-LTSS Medicare duals (65+ and <65 24-month SSDI), and
  institutional LTSS residents receive distinct primary-source-grounded costs.
- Non-expansion states (all 11 FY 2023 non-expansion states plus suppressed VT):
  ``ADULT_OTHER`` produces strictly positive, state-price-adjusted adult costs
  with zero NaN / divide-by-zero failures.
- Household isolation (#10835): adding household members or separate households
  leaves every individual's ``medicaid_cost_if_enrolled`` unchanged.
- Dataset mode (#8669): within-cell SLCSP allocation recovers each
  ``(state, medicaid_cost_group)`` anchor, reform-branch eligibility expansion
  freezes baseline cell averages so existing enrollees' costs never shrink, and
  stored ``medicaid_slcsp_group_average_cost_index`` makes costs invariant to
  arbitrary ``person_weight`` reweighting.

Why Python: exercises multi-branch reforms, ``is_over_dataset`` population
aggregation, stored-input weight-reweighting linearity, atomic parameter
extension guards on minimal trees, and exhaustive 51-state parameter integrity
that single-household YAML tests cannot represent.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.parameters.uprating_extensions import (
    extend_medicaid_per_enrollee,
)
from policyengine_us.system import system
from policyengine_us.variables.gov.hhs.medicaid.costs.state_aggregate_helpers import (
    sum_by_state_and_group,
)

PARAMETERS = system.parameters
CMS = PARAMETERS.calibration.gov.hhs.cms
PER_ENROLLEE = PARAMETERS.calibration.gov.hhs.medicaid.per_enrollee
PER_ENROLLEE_DIR = (
    Path(__file__).parents[2] / "parameters/calibration/gov/hhs/medicaid/per_enrollee"
)

ALL_51_JURISDICTIONS = frozenset(
    {
        "AK",
        "AL",
        "AR",
        "AZ",
        "CA",
        "CO",
        "CT",
        "DC",
        "DE",
        "FL",
        "GA",
        "HI",
        "IA",
        "ID",
        "IL",
        "IN",
        "KS",
        "KY",
        "LA",
        "MA",
        "MD",
        "ME",
        "MI",
        "MN",
        "MO",
        "MS",
        "MT",
        "NC",
        "ND",
        "NE",
        "NH",
        "NJ",
        "NM",
        "NV",
        "NY",
        "OH",
        "OK",
        "OR",
        "PA",
        "RI",
        "SC",
        "SD",
        "TN",
        "TX",
        "UT",
        "VA",
        "VT",
        "WA",
        "WI",
        "WV",
        "WY",
    }
)

FY2023_NON_EXPANSION_STATES = frozenset(
    {"AL", "FL", "GA", "KS", "MS", "NC", "SC", "TN", "TX", "WI", "WY"}
)


def _independent_factor_from_2023(year: int) -> float:
    """Closed-form bridged CMS NHE factor from 2023 to ``year``."""
    if year == 2023:
        return 1.0
    if year < 2023:
        return CMS.nhe_per_capita(f"{year}-01-01") / CMS.nhe_per_capita("2023-01-01")
    if year in (2024, 2025):
        return CMS.nhe_per_capita(f"{year}-01-01") / CMS.nhe_per_capita("2023-01-01")
    bridge_2023_to_2025 = CMS.nhe_per_capita("2025-01-01") / CMS.nhe_per_capita(
        "2023-01-01"
    )
    post_unwinding = CMS.medicaid_spending_per_enrollee(
        f"{year}-01-01"
    ) / CMS.medicaid_spending_per_enrollee("2025-01-01")
    return bridge_2023_to_2025 * post_unwinding


# --- 1. Parameter completeness & primary-source verification ---


def test_per_enrollee_state_tables_cover_all_51_jurisdictions():
    for table in ("child", "other_adult", "new_adult", "disabled", "total"):
        raw = yaml.safe_load((PER_ENROLLEE_DIR / f"{table}.yaml").read_text())
        states = {k for k in raw if len(k) == 2 and k.isupper()}
        assert states == ALL_51_JURISDICTIONS, table

    # Non-expansion states and VT (Footnote 10) hold 0 in raw new_adult YAML;
    # all 39 expansion states + DC hold strictly positive FY 2023 values.
    raw_new_adult = yaml.safe_load((PER_ENROLLEE_DIR / "new_adult.yaml").read_text())
    for st in ALL_51_JURISDICTIONS:
        val = next(iter(raw_new_adult[st].values()))
        if st in FY2023_NON_EXPANSION_STATES or st == "VT":
            assert val == 0, st
        else:
            assert val > 0, st


def test_primary_source_fy2023_benchmarks_match_macpac_and_medpac():
    # MACPAC MACStats (Feb 2026) Exhibit 22 FY 2023 national full-benefit FYE.
    assert PER_ENROLLEE.national.child("2023-01-01") == pytest.approx(4_056.98)
    assert PER_ENROLLEE.national.other_adult("2023-01-01") == pytest.approx(6_816.81)
    assert PER_ENROLLEE.national.new_adult("2023-01-01") == pytest.approx(8_098.65)
    assert PER_ENROLLEE.national.disabled("2023-01-01") == pytest.approx(30_435.65)
    assert PER_ENROLLEE.national.total("2023-01-01") == pytest.approx(9_859.23)

    # New Jersey Exhibit 22 anchors cited in #10778.
    assert PER_ENROLLEE.child.NJ("2023-01-01") == pytest.approx(4_203.07)
    assert PER_ENROLLEE.disabled.NJ("2023-01-01") == pytest.approx(38_687.91)

    # MedPAC-MACPAC Dec 2025 Exhibit 16 non-institutional disabled factor
    # (1 - 0.11) / (1 - 0.04) = 0.927083..., stored as 0.9271.
    assert PER_ENROLLEE.disabled_non_institutional_factor(
        "2023-01-01"
    ) == pytest.approx(0.9271)
    assert PER_ENROLLEE.disabled_non_institutional_factor(
        "2034-01-01"
    ) == pytest.approx(0.9271)

    # MACStats Exhibit 19 + MedPAC-MACPAC Exhibit 29 non-LTSS Medicare dual
    # wraparound: $1,839 Medicare premiums + $3,198.80 acute wraparound = $5,037.80.
    assert PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        "2023-01-01"
    ) == pytest.approx(1_839.0)
    assert PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound(
        "2023-01-01"
    ) == pytest.approx(3_198.80)
    assert PER_ENROLLEE.institutional_ltss("2023-01-01") == pytest.approx(61_030.0)


@pytest.mark.parametrize(
    "year", [2013, 2020, 2022, 2023, 2024, 2025, 2026, 2031, 2034, 2050, 2100]
)
def test_per_enrollee_parameters_follow_bridged_nhe_path_across_all_years(year):
    factor = _independent_factor_from_2023(year)
    assert PER_ENROLLEE.child.NJ(f"{year}-01-01") == pytest.approx(
        4_203.07 * factor, rel=1e-6
    )
    assert PER_ENROLLEE.national.new_adult(f"{year}-01-01") == pytest.approx(
        8_098.65 * factor, rel=1e-6
    )
    assert PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        f"{year}-01-01"
    ) == pytest.approx(1_839.0 * factor, rel=1e-6)
    assert PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound(
        f"{year}-01-01"
    ) == pytest.approx(3_198.80 * factor, rel=1e-6)
    assert PER_ENROLLEE.institutional_ltss(f"{year}-01-01") == pytest.approx(
        61_030.0 * factor, rel=1e-6
    )
    # Non-expansion state raw zero stays 0 across all years (preserving fallback).
    assert PER_ENROLLEE.new_adult.TX(f"{year}-01-01") == 0.0


# --- 2. Issue #8497: Policy-pathway invariance ---


def test_pathway_reclassification_from_adult_to_ssi_changes_cost_by_zero():
    """Issue #8497: lifting the SSI resource limit reclassifies an already-enrolled
    disabled adult from ADULT to SSI_RECIPIENT without changing medicaid_cost."""
    situation = {
        "people": {
            "adult": {
                "age": {2026: 45},
                "meets_ssi_disability_criteria": {2026: True},
                "employment_income": {2026: 0},
                "ssi_countable_resources": {2026: 5_000},
                "takes_up_medicaid_if_eligible": {2026: True},
                "takes_up_ssi_if_eligible": {2026: True},
            }
        },
        "households": {"household": {"members": ["adult"], "state_code": {2026: "NC"}}},
    }
    # Reform raises the single SSI resource limit from $2,000 to $10,000,
    # moving this adult into SSI_RECIPIENT Medicaid while keeping enrollment
    # and traits identical.
    reform = Reform.from_dict(
        {
            "gov.ssa.ssi.eligibility.resources.limit.individual": {
                "2026-01-01.2026-12-31": 10_000
            }
        },
        country_id="us",
    )
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=reform)

    assert baseline.calculate("medicaid_enrolled", 2026)[0]
    assert reformed.calculate("medicaid_enrolled", 2026)[0]
    base_cat = str(baseline.calculate("medicaid_category", 2026, decode_enums=True)[0])
    ref_cat = str(reformed.calculate("medicaid_category", 2026, decode_enums=True)[0])
    assert base_cat != ref_cat
    assert ref_cat == "SSI_RECIPIENT"

    assert (
        str(baseline.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "DISABLED_NON_MEDICARE"
    )
    assert (
        str(reformed.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "DISABLED_NON_MEDICARE"
    )
    base_cost = float(baseline.calculate("medicaid_cost", 2026)[0])
    ref_cost = float(reformed.calculate("medicaid_cost", 2026)[0])
    assert base_cost > 0
    assert ref_cost - base_cost == pytest.approx(0.0, abs=1e-6)


# --- 3. Issue #10778: Eligibility-group & non-LTSS Medicare dual differentiation ---


def test_group_and_non_ltss_dual_differentiation_in_nj():
    """Issue #10778: child, parent, childless adult, disabled 17yo SSI child,
    community non-LTSS Medicare duals (65+ and <65 SSDI), and LTSS resident."""
    names = [
        "child_10",
        "disabled_17_ssi",
        "parent_35",
        "adult_40",
        "senior_dual_70",
        "ssdi_dual_45",
        "ltss_80",
    ]
    sim = Simulation(
        situation={
            "people": {
                "child_10": {"age": {2023: 10}},
                "disabled_17_ssi": {
                    "age": {2023: 17},
                    "meets_ssi_disability_criteria": {2023: True},
                },
                "parent_35": {"age": {2023: 35}, "is_parent": {2023: True}},
                "adult_40": {"age": {2023: 40}},
                "senior_dual_70": {"age": {2023: 70}},
                "ssdi_dual_45": {
                    "age": {2023: 45},
                    "is_disabled": {2023: True},
                    "social_security_disability": {2023: 18_000},
                    "months_receiving_social_security_disability": {2023: 30},
                },
                "ltss_80": {
                    "age": {2023: 80},
                    "receives_medicaid_long_term_care_services": {2023: True},
                },
            },
            "tax_units": {f"tu_{i}": {"members": [n]} for i, n in enumerate(names)},
            "families": {f"f_{i}": {"members": [n]} for i, n in enumerate(names)},
            "spm_units": {f"s_{i}": {"members": [n]} for i, n in enumerate(names)},
            "households": {"h": {"members": names, "state_code": {2023: "NJ"}}},
        }
    )
    groups = [
        str(g) for g in sim.calculate("medicaid_cost_group", 2023, decode_enums=True)
    ]
    costs = sim.calculate("medicaid_cost_if_enrolled", 2023)

    assert groups == [
        "CHILD",
        "DISABLED_NON_MEDICARE",
        "ADULT_PARENT_OR_PREGNANT",
        "ADULT_OTHER",
        "MEDICARE_DUAL_NON_LTSS",
        "MEDICARE_DUAL_NON_LTSS",
        "LTSS",
    ]
    # NJ FY 2023 primary-source bounds & exact differentiation.
    assert 4_000 < costs[0] < 4_500  # NJ child ($4,203.07)
    assert costs[1] == pytest.approx(
        38_687.91 * 0.9271, rel=1e-5
    )  # NJ disabled non-inst
    assert 6_500 < costs[2] < 8_000  # NJ parent ($7,350.98)
    assert 6_500 < costs[3] < 8_000  # NJ expansion adult ($7,248.30)
    # Community non-LTSS Medicare duals (~$5,287 in FY 2023 NJ, NOT $15k-$25k!)
    assert 3_500 < costs[4] < 5_600
    assert costs[5] == pytest.approx(costs[4], rel=1e-6)
    # Institutional LTSS resident gets institutional rate (~$65.8k in FY 2023 NJ).
    assert costs[6] > 60_000


# --- 4. Non-expansion states & Vermont fallback ---


@pytest.mark.parametrize("state", sorted(FY2023_NON_EXPANSION_STATES | {"VT"}))
def test_non_expansion_states_and_vermont_produce_valid_positive_adult_costs(state):
    sim = Simulation(
        situation={
            "people": {
                "child": {"age": {2026: 10}},
                "adult": {"age": {2026: 40}},
                "disabled": {"age": {2026: 40}, "is_disabled": {2026: True}},
                "dual": {"age": {2026: 70}},
            },
            "tax_units": {
                "tu1": {"members": ["child"]},
                "tu2": {"members": ["adult"]},
                "tu3": {"members": ["disabled"]},
                "tu4": {"members": ["dual"]},
            },
            "households": {
                "h": {
                    "members": ["child", "adult", "disabled", "dual"],
                    "state_code": {2026: state},
                }
            },
        }
    )
    costs = sim.calculate("medicaid_cost_if_enrolled", 2026)
    assert np.all(np.isfinite(costs))
    assert np.all(costs > 0)
    # ADULT_OTHER must match national.new_adult * (total[state] / national.total).
    expected_adult = PER_ENROLLEE.national.new_adult("2026-01-01") * (
        getattr(PER_ENROLLEE.total, state)("2026-01-01")
        / PER_ENROLLEE.national.total("2026-01-01")
    )
    assert float(costs[1]) == pytest.approx(expected_adult, rel=1e-5)


# --- 5. Issue #10835: Household isolation ---


def test_household_isolation_lone_vs_multi_member_and_multi_household():
    lone_child = Simulation(
        situation={
            "people": {"child": {"age": {2026: 8}}},
            "households": {"h": {"members": ["child"], "state_code": {2026: "TX"}}},
        }
    )
    lone_adult = Simulation(
        situation={
            "people": {"adult": {"age": {2026: 45}}},
            "households": {"h": {"members": ["adult"], "state_code": {2026: "TX"}}},
        }
    )
    combined = Simulation(
        situation={
            "people": {
                "child": {"age": {2026: 8}},
                "sibling": {"age": {2026: 16}},
                "adult": {"age": {2026: 45}},
                "senior": {"age": {2026: 72}},
            },
            "tax_units": {
                "tu_kids": {"members": ["child", "sibling"]},
                "tu_adult": {"members": ["adult"]},
                "tu_senior": {"members": ["senior"]},
            },
            "families": {
                "f1": {"members": ["child", "sibling"]},
                "f2": {"members": ["adult"]},
                "f3": {"members": ["senior"]},
            },
            "spm_units": {
                "s1": {"members": ["child", "sibling"]},
                "s2": {"members": ["adult"]},
                "s3": {"members": ["senior"]},
            },
            "households": {
                "h1": {"members": ["child", "sibling"], "state_code": {2026: "TX"}},
                "h2": {"members": ["adult", "senior"], "state_code": {2026: "TX"}},
            },
        }
    )

    c_child_lone = float(lone_child.calculate("medicaid_cost_if_enrolled", 2026)[0])
    c_adult_lone = float(lone_adult.calculate("medicaid_cost_if_enrolled", 2026)[0])
    combined_costs = combined.calculate("medicaid_cost_if_enrolled", 2026)

    assert float(combined_costs[0]) == pytest.approx(c_child_lone, rel=1e-6)
    assert float(combined_costs[1]) == pytest.approx(c_child_lone, rel=1e-6)
    assert float(combined_costs[2]) == pytest.approx(c_adult_lone, rel=1e-6)


# --- 6. Issue #8669: Dataset mode, reform freezing, & stored-input weight linearity ---


def test_dataset_mode_reform_expansion_freezes_baseline_group_averages():
    """Expanding Medicaid eligibility on a reform branch must NOT shrink existing
    enrollees' per-person Medicaid cost."""
    situation = {
        "people": {
            "base_enrollee": {
                "age": {2026: 25},
                "is_medicaid_eligible": {2026: True},
                "medicaid_slcsp_cost_index": {2026: 100.0},
            },
            "newly_eligible": {
                "age": {2026: 60},
                "is_medicaid_eligible": {2026: False},
                "medicaid_slcsp_cost_index": {2026: 300.0},
            },
        },
        "tax_units": {
            "tu1": {"members": ["base_enrollee"]},
            "tu2": {"members": ["newly_eligible"]},
        },
        "families": {
            "f1": {"members": ["base_enrollee"]},
            "f2": {"members": ["newly_eligible"]},
        },
        "spm_units": {
            "s1": {"members": ["base_enrollee"]},
            "s2": {"members": ["newly_eligible"]},
        },
        "households": {
            "h1": {
                "members": ["base_enrollee"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 1_000.0},
            },
            "h2": {
                "members": ["newly_eligible"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 1_000.0},
            },
        },
    }

    class NoOpReform(Reform):
        def apply(self):
            pass

    reformed = Simulation(situation=situation, reform=NoOpReform)
    reformed.is_over_dataset = True
    reformed.baseline.is_over_dataset = True

    base_costs = reformed.baseline.calculate("medicaid_cost", 2026)
    # Expand Medicaid enrollment to the older (SLCSP=300) adult on the reform branch.
    reformed.set_input("medicaid_enrolled", 2026, [True, True])
    ref_costs = reformed.calculate("medicaid_cost", 2026)

    # Baseline enrollee keeps exact same Medicaid cost; newly enrolled older adult
    # receives 3x the baseline enrollee's cost (frozen baseline mean = 100).
    assert float(ref_costs[0]) == pytest.approx(float(base_costs[0]), rel=1e-6)
    assert float(ref_costs[1]) == pytest.approx(float(base_costs[0]) * 3.0, rel=1e-6)


def test_stored_group_average_index_preserves_populace_weight_linearity():
    """Issue #8669: storing medicaid_slcsp_group_average_cost_index on a dataset
    keeps per-person medicaid_cost_if_enrolled invariant when person_weight is
    reweighted."""
    situation = {
        "people": {
            "p1": {
                "age": {2026: 30},
                "medicaid_slcsp_cost_index": {2026: 100.0},
                "medicaid_enrolled": {2026: True},
            },
            "p2": {
                "age": {2026: 55},
                "medicaid_slcsp_cost_index": {2026: 250.0},
                "medicaid_enrolled": {2026: True},
            },
        },
        "tax_units": {"tu1": {"members": ["p1"]}, "tu2": {"members": ["p2"]}},
        "families": {"f1": {"members": ["p1"]}, "f2": {"members": ["p2"]}},
        "spm_units": {"s1": {"members": ["p1"]}, "s2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {2026: "CA"}},
            "h2": {"members": ["p2"], "state_code": {2026: "CA"}},
        },
    }
    sim_a = Simulation(situation=situation)
    sim_a.is_over_dataset = True
    sim_a.set_input("person_weight", 2026, [1_000.0, 1_000.0])
    stored_avg = sim_a.calculate("medicaid_slcsp_group_average_cost_index", 2026)
    costs_a = sim_a.calculate("medicaid_cost_if_enrolled", 2026)

    sim_b = Simulation(situation=situation)
    sim_b.is_over_dataset = True
    sim_b.set_input("person_weight", 2026, [5_000.0, 200.0])
    sim_b.set_input("medicaid_slcsp_group_average_cost_index", 2026, stored_avg)
    costs_b = sim_b.calculate("medicaid_cost_if_enrolled", 2026)

    np.testing.assert_allclose(costs_b, costs_a, rtol=1e-6)


def test_sum_by_state_and_group_isolates_cells_and_handles_empty():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    states = np.array(["TX", "TX", "TX", "CA", "CA"])
    groups = np.array(["CHILD", "ADULT_OTHER", "CHILD", "CHILD", "ADULT_OTHER"])
    np.testing.assert_allclose(
        sum_by_state_and_group(values, states, groups),
        [4.0, 2.0, 4.0, 4.0, 5.0],
    )
    empty = sum_by_state_and_group(np.array([]), np.array([]), np.array([]))
    assert empty.size == 0


# --- 7. extend_medicaid_per_enrollee override preservation & atomic guards ---


def _minimal_per_enrollee_tree(
    child_nj=None,
    nhe_pc=None,
    medicaid_pe=None,
):
    return ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "hhs": {
                        "cms": {
                            "medicaid_spending_per_enrollee": {
                                "values": medicaid_pe
                                or {
                                    "2022-01-01": 8_893.0,
                                    "2023-01-01": 9_473.0,
                                    "2024-01-01": 11_050.0,
                                    "2025-01-01": 12_442.0,
                                    "2026-01-01": 13_082.0,
                                    "2027-01-01": 13_730.0,
                                }
                            },
                            "nhe_per_capita": {
                                "values": nhe_pc
                                or {
                                    "2022-01-01": 13_689.0,
                                    "2023-01-01": 14_580.0,
                                    "2024-01-01": 15_474.0,
                                    "2025-01-01": 16_486.0,
                                    "2026-01-01": 17_496.0,
                                    "2027-01-01": 18_295.0,
                                }
                            },
                        },
                        "medicaid": {
                            "per_enrollee": {
                                "child": {
                                    "NJ": {
                                        "values": child_nj or {"2023-01-01": 4_200.0}
                                    }
                                },
                                "other_adult": {
                                    "NJ": {"values": {"2023-01-01": 7_350.0}}
                                },
                                "new_adult": {
                                    "NJ": {"values": {"2023-01-01": 7_250.0}}
                                },
                                "disabled": {
                                    "NJ": {"values": {"2023-01-01": 38_700.0}}
                                },
                                "total": {"NJ": {"values": {"2023-01-01": 10_600.0}}},
                                "national": {
                                    "child": {"values": {"2023-01-01": 4_057.0}},
                                    "other_adult": {"values": {"2023-01-01": 6_817.0}},
                                    "new_adult": {"values": {"2023-01-01": 8_099.0}},
                                    "disabled": {"values": {"2023-01-01": 30_436.0}},
                                    "total": {"values": {"2023-01-01": 9_859.0}},
                                },
                                "disabled_non_institutional_factor": {
                                    "values": {"2022-01-01": 0.9271}
                                },
                                "medicare_dual_non_ltss": {
                                    "medicare_premiums": {
                                        "values": {"2023-01-01": 1_839.0}
                                    },
                                    "acute_wraparound": {
                                        "values": {"2023-01-01": 3_199.0}
                                    },
                                },
                                "institutional_ltss": {
                                    "values": {"2023-01-01": 61_030.0}
                                },
                            }
                        },
                    }
                }
            }
        },
    )


def test_extend_medicaid_per_enrollee_preserves_overrides_and_backfills():
    tree = _minimal_per_enrollee_tree(
        child_nj={"2023-01-01": 4_200.0, "2026-01-01": 6_000.0}
    )
    extend_medicaid_per_enrollee(tree, start_year=2022, end_year=2027)
    ch = tree.calibration.gov.hhs.medicaid.per_enrollee.child.NJ
    assert ch("2022-01-01") == pytest.approx(4_200.0 * (13_689.0 / 14_580.0))
    assert ch("2023-01-01") == 4_200.0
    assert ch("2024-01-01") == pytest.approx(4_200.0 * (15_474.0 / 14_580.0))
    assert ch("2025-01-01") == pytest.approx(4_200.0 * (16_486.0 / 14_580.0))
    assert ch("2026-01-01") == 6_000.0
    assert ch("2027-01-01") == pytest.approx(6_000.0 * (13_730.0 / 13_082.0))
    # Dimensionless factor untouched.
    assert (
        tree.calibration.gov.hhs.medicaid.per_enrollee.disabled_non_institutional_factor(
            "2027-01-01"
        )
        == 0.9271
    )


def test_extend_medicaid_per_enrollee_is_atomic_on_invalid_input():
    tree = _minimal_per_enrollee_tree(child_nj={"2023-01-01": -100.0})
    with pytest.raises(ValueError, match="non-negative"):
        extend_medicaid_per_enrollee(tree, start_year=2022, end_year=2027)
    # Neither other_adult nor institutional_ltss was mutated before validation failed.
    assert (
        len(tree.calibration.gov.hhs.medicaid.per_enrollee.other_adult.NJ.values_list)
        == 1
    )
    assert (
        len(
            tree.calibration.gov.hhs.medicaid.per_enrollee.institutional_ltss.values_list
        )
        == 1
    )
