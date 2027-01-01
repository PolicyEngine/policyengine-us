"""Policy-invariant Medicaid cost groups, MACPAC state anchors, and dual valuation.

Tests the PR M2 Medicaid cost architecture (advancing #10778 and resolving #8497,
while preserving #8669 stored-denominator Populace linearity and #10835 household
isolation):

- Completeness of the MACPAC MACStats FY 2023 and FY 2024 Exhibit 22 full-benefit
  FYE per-enrollee tables across all 51 jurisdictions, with each FY 2024 column
  adding up to MACPAC's, plus exact national benchmarks (child, other_adult,
  new_adult, disabled, aged, total) and MedPAC-MACPAC non-institutional /
  non-LTSS dual / institutional LTSS parameters.
- Backward (2013-2022) and forward (2025-2100) projection of
  ``calibration.gov.hhs.medicaid.per_enrollee`` by the calculated parameter
  ``medicaid_per_enrollee``, preserving authored/mid-year overrides, custom
  projection horizons without out-of-range writes or None gaps, and
  validation of authored values.
- Policy-invariance (#8497):
  - Reclassifying an already-enrolled disabled adult across legal Medicaid
    pathways (``ADULT`` -> ``SSI_RECIPIENT`` via an SSI asset-limit reform)
    changes ``medicaid_cost`` by exactly $0.00.
  - Reforming IRS dependent age limits (``gov.irs.dependent.ineligible_age``)
    leaves ``medicaid_cost_group`` and ``medicaid_cost`` unchanged ($0.00).
  - Reforming Medicare eligibility age leaves ``medicaid_cost_group`` strictly
    unchanged (``AGED``) while properly switching ``medicaid_cost_if_enrolled``
    between secondary Medicare wraparound and primary-payer aged Medicaid under
    42 U.S.C. 1396a(a)(25).
- Eligibility-group & dual differentiation (#10778): children, parents/pregnant
  adults, childless adults, aged without Medicare, non-Medicare disabled
  enrollees (including a 17-year-old SSI child), community non-LTSS Medicare
  duals (65+ and <65 24-month SSDI), and institutional LTSS residents receive
  distinct primary-source-grounded costs.
- Non-expansion states (all 10 FY 2024 non-expansion states plus suppressed VT):
  ``ADULT_OTHER`` produces strictly positive, state-price-adjusted adult costs
  with zero NaN / divide-by-zero failures.
- Household isolation (#10835): adding household members or separate households
  leaves every individual's ``medicaid_cost_if_enrolled`` unchanged.
- The DISABLED cell (#12744): a program disability, never ``is_disabled``,
  defines the group; its relative index is 1.0 for every member in dataset
  mode, and its price ignores the index on constructor and named reform
  branches and when an older index is stored on the dataset or supplied as a
  current-law value; and
  reforms that cut or end Social Security disability benefits or SSI never move
  the group, and move the price only for a recipient whose Medicare rests on the
  benefit. The exception is a constructor reform that neutralizes a benefit's
  public name, which makes core drop amounts supplied under it.
- Dataset mode (#8669): within-cell SLCSP allocation recovers each
  ``(state, valuation cell)`` anchor exactly (including with zero-index
  enrollees), reform-branch eligibility expansion freezes both numerator and
  denominator (including NY/VT family-tier shares), and storing
  ``medicaid_slcsp_relative_cost_index`` makes ``medicaid_cost`` strictly
  linear in weights and exact under ``calculate_chunked``.

Why Python: exercises multi-branch reforms, ``is_over_dataset`` population
aggregation, ``calculate_chunked``, stored-input weight-reweighting linearity,
atomic parameter extension guards on minimal trees, and exhaustive 51-state
parameter integrity that single-household YAML tests cannot represent.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from policyengine_core.reforms import Reform
from policyengine_core.simulations import CurrentLawValues, PeriodKey

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import US_ENTITIES, USSingleYearDataset
from policyengine_us.model_api import MONTH, YEAR, Person, Variable
from policyengine_us.system import system
from policyengine_us.tests.core._parameter_trees import (
    grown,
    metadata_in_file,
    tree_from_data,
)
from policyengine_us.tools.calculate_chunked import (
    BASELINE_BRANCH_READER_VARIABLES,
    POPULATION_AGGREGATE_VARIABLES,
    STATE_AGGREGATE_VARIABLES,
    calculate_chunked,
)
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
# North Carolina expanded coverage on December 1, 2023.
FY2024_NON_EXPANSION_STATES = FY2023_NON_EXPANSION_STATES - {"NC"}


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
    for table in ("child", "other_adult", "new_adult", "disabled", "aged", "total"):
        raw = yaml.safe_load((PER_ENROLLEE_DIR / f"{table}.yaml").read_text())
        states = {k for k in raw if len(k) == 2 and k.isupper()}
        assert states == ALL_51_JURISDICTIONS, table
        for st in states:
            dates = {str(date) for date in raw[st]}
            assert dates == {"2023-01-01", "2024-01-01"}, (table, st)

    # Non-expansion states and VT (Footnote 10) hold 0 in raw new_adult YAML;
    # every other expansion state and DC holds a strictly positive value.
    raw_new_adult = yaml.safe_load((PER_ENROLLEE_DIR / "new_adult.yaml").read_text())
    for st in ALL_51_JURISDICTIONS:
        values = {str(date): value for date, value in raw_new_adult[st].items()}
        for date, non_expansion in (
            ("2023-01-01", FY2023_NON_EXPANSION_STATES),
            ("2024-01-01", FY2024_NON_EXPANSION_STATES),
        ):
            if st in non_expansion or st == "VT":
                assert values[date] == 0, (st, date)
            else:
                assert values[date] > 0, (st, date)


def test_fy2024_state_tables_add_up_to_macpac_columns():
    # Sums of the full-benefit columns in MACPAC's Exhibit 22 spreadsheet (Dec
    # 2026), each cell to the cent. Vermont, which MACPAC withholds, and Texas's
    # new adults (43 people; stored as 0) are left out.
    for table, column_total in {
        "child": 237_937.17,
        "other_adult": 397_262.61,
        "new_adult": 352_562.03,
        "disabled": 1_767_792.28,
        "aged": 1_684_558.22,
        "total": 567_989.85,
    }.items():
        raw = yaml.safe_load((PER_ENROLLEE_DIR / f"{table}.yaml").read_text())
        fy2024 = [
            value
            for st in ALL_51_JURISDICTIONS - {"VT"}
            for date, value in raw[st].items()
            if str(date) == "2024-01-01"
        ]
        assert sum(fy2024) == pytest.approx(column_total, abs=0.005), table


def test_primary_source_fy2023_benchmarks_match_macpac_and_medpac():
    # MACPAC MACStats (Feb 2026) Exhibit 22 FY 2023 national full-benefit FYE.
    assert PER_ENROLLEE.national.child("2023-01-01") == pytest.approx(4_056.98)
    assert PER_ENROLLEE.national.other_adult("2023-01-01") == pytest.approx(6_816.81)
    assert PER_ENROLLEE.national.new_adult("2023-01-01") == pytest.approx(8_098.65)
    assert PER_ENROLLEE.national.disabled("2023-01-01") == pytest.approx(30_435.65)
    assert PER_ENROLLEE.national.aged("2023-01-01") == pytest.approx(26_484.00)
    assert PER_ENROLLEE.national.total("2023-01-01") == pytest.approx(9_859.23)

    # New Jersey Exhibit 22 anchors cited in #10778.
    assert PER_ENROLLEE.child.NJ("2023-01-01") == pytest.approx(4_203.07)
    assert PER_ENROLLEE.disabled.NJ("2023-01-01") == pytest.approx(38_687.91)
    assert PER_ENROLLEE.aged.NJ("2023-01-01") == pytest.approx(28_649.62)

    # MedPAC-MACPAC Dec 2025 Exhibits 16 & 17 non-institutional shares:
    # Disabled (Exhibit 16): 1 - 0.11 = 0.89; Aged (Exhibit 17): 1 - 0.48 = 0.52.
    assert PER_ENROLLEE.disabled_non_institutional_factor(
        "2023-01-01"
    ) == pytest.approx(0.89)
    assert PER_ENROLLEE.disabled_non_institutional_factor(
        "2034-01-01"
    ) == pytest.approx(0.89)
    assert PER_ENROLLEE.aged_non_institutional_factor("2023-01-01") == pytest.approx(
        0.52
    )
    assert PER_ENROLLEE.aged_non_institutional_factor("2034-01-01") == pytest.approx(
        0.52
    )

    # MACStats Exhibit 19 ($1,839 FY 2023 Medicare premiums) + MedPAC-MACPAC
    # Exhibits 18 & 29 enrollment-weighted CY 2022 non-LTSS dual acute wraparound
    # ($18.827B / 4.222M = $4,459.26).
    assert PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        "2023-01-01"
    ) == pytest.approx(1_839.0)
    assert PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound(
        "2022-01-01"
    ) == pytest.approx(4_459.26)
    expected_2023_acute = 4_459.26 * (14_580.0 / 13_689.0)
    assert PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound(
        "2023-01-01"
    ) == pytest.approx(expected_2023_acute, rel=1e-6)
    assert PER_ENROLLEE.institutional_ltss("2023-01-01") == pytest.approx(61_030.0)
    assert PER_ENROLLEE.hcbs_ltss("2023-01-01") == pytest.approx(53_526.0)


def test_primary_source_fy2024_benchmarks_match_macpac():
    # MACPAC MACStats (Dec 2026) Exhibit 22 FY 2024 national full-benefit FYE.
    national = PER_ENROLLEE.national
    assert national.child("2024-01-01") == pytest.approx(4_701.62)
    assert national.other_adult("2024-01-01") == pytest.approx(7_728.63)
    assert national.new_adult("2024-01-01") == pytest.approx(8_713.97)
    assert national.disabled("2024-01-01") == pytest.approx(34_557.05)
    assert national.aged("2024-01-01") == pytest.approx(29_193.94)
    assert national.total("2024-01-01") == pytest.approx(11_452.09)

    assert PER_ENROLLEE.child.NJ("2024-01-01") == pytest.approx(4_140.46)
    assert PER_ENROLLEE.new_adult.NC("2024-01-01") == pytest.approx(9_776.94)
    # Vermont total, unrounded: $11,452.0936 x (11,538.0278 / 10,746.4968).
    assert PER_ENROLLEE.total.VT("2024-01-01") == pytest.approx(12_295.60)

    # Exhibit 19 Medicare premiums; Exhibits 14, 20 and 21 for LTSS users.
    assert PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        "2024-01-01"
    ) == pytest.approx(1_895.0)
    assert PER_ENROLLEE.institutional_ltss("2024-01-01") == pytest.approx(66_759.0)
    assert PER_ENROLLEE.hcbs_ltss("2024-01-01") == pytest.approx(54_043.0)


@pytest.mark.parametrize(
    "year", [2013, 2020, 2022, 2023, 2024, 2025, 2026, 2031, 2034, 2050, 2100]
)
def test_per_enrollee_parameters_follow_bridged_nhe_path_across_all_years(year):
    # Years through 2023 follow the FY 2023 tables; later years the FY 2024 ones.
    factor = _independent_factor_from_2023(year)
    if year <= 2023:
        nj_child, tx_aged, new_adult = 4_203.07, 24_874.14, 8_098.65
        premiums, institutional, hcbs = 1_839.0, 61_030.0, 53_526.0
        growth = factor
    else:
        nj_child, tx_aged, new_adult = 4_140.46, 25_915.19, 8_713.97
        premiums, institutional, hcbs = 1_895.0, 66_759.0, 54_043.0
        growth = factor / _independent_factor_from_2023(2024)
    assert PER_ENROLLEE.child.NJ(f"{year}-01-01") == pytest.approx(
        nj_child * growth, rel=1e-6
    )
    assert PER_ENROLLEE.aged.TX(f"{year}-01-01") == pytest.approx(
        tx_aged * growth, rel=1e-6
    )
    assert PER_ENROLLEE.national.new_adult(f"{year}-01-01") == pytest.approx(
        new_adult * growth, rel=1e-6
    )
    assert PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        f"{year}-01-01"
    ) == pytest.approx(premiums * growth, rel=1e-6)
    # The dual acute wraparound has one authored year (CY 2022), so it keeps its path.
    expected_2023_acute = 4_459.26 * (14_580.0 / 13_689.0)
    assert PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound(
        f"{year}-01-01"
    ) == pytest.approx(expected_2023_acute * factor, rel=1e-6)
    assert PER_ENROLLEE.institutional_ltss(f"{year}-01-01") == pytest.approx(
        institutional * growth, rel=1e-6
    )
    assert PER_ENROLLEE.hcbs_ltss(f"{year}-01-01") == pytest.approx(
        hcbs * growth, rel=1e-6
    )
    # Non-expansion state raw zero stays 0 across all years (preserving fallback).
    assert PER_ENROLLEE.new_adult.TX(f"{year}-01-01") == 0.0


# --- 2. Issue #8497: Policy-pathway & tax-parameter invariance ---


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
        == "DISABLED"
    )
    assert (
        str(reformed.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "DISABLED"
    )
    base_cost = float(baseline.calculate("medicaid_cost", 2026)[0])
    ref_cost = float(reformed.calculate("medicaid_cost", 2026)[0])
    assert base_cost > 0
    assert ref_cost - base_cost == pytest.approx(0.0, abs=1e-6)


def test_irs_dependent_age_reform_leaves_cost_group_and_cost_unchanged():
    """Lowering the IRS dependent non-student age limit from 19 to 18 must NOT
    flip a caretaker adult with an 18-year-old minor out of ADULT_PARENT_OR_PREGNANT."""
    situation = {
        "people": {
            "adult": {
                "age": {2026: 40},
                "is_medicaid_eligible": {2026: True},
            },
            "teen_18": {
                "age": {2026: 18},
                "is_medicaid_eligible": {2026: True},
            },
        },
        "tax_units": {"tu": {"members": ["adult", "teen_18"]}},
        "families": {"f": {"members": ["adult", "teen_18"]}},
        "spm_units": {"s": {"members": ["adult", "teen_18"]}},
        "households": {
            "h": {"members": ["adult", "teen_18"], "state_code": {2026: "NY"}}
        },
    }
    reform = Reform.from_dict(
        {"gov.irs.dependent.ineligible_age.non_student": {"2026-01-01.2026-12-31": 18}},
        country_id="us",
    )
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=reform)

    # Confirm the IRS reform actually altered inferred tax-unit roles while
    # medicaid_cost_group and medicaid_cost stayed strictly invariant.
    assert baseline.calculate("is_tax_unit_dependent", 2026)[1]
    assert not reformed.calculate("is_tax_unit_dependent", 2026)[1]

    base_groups = [
        str(g)
        for g in baseline.calculate("medicaid_cost_group", 2026, decode_enums=True)
    ]
    ref_groups = [
        str(g)
        for g in reformed.calculate("medicaid_cost_group", 2026, decode_enums=True)
    ]
    assert base_groups == ["ADULT_PARENT_OR_PREGNANT", "CHILD"]
    assert ref_groups == base_groups

    base_cost = baseline.calculate("medicaid_cost", 2026)
    ref_cost = reformed.calculate("medicaid_cost", 2026)
    np.testing.assert_allclose(ref_cost, base_cost, rtol=0, atol=1e-6)


def test_medicare_eligibility_reform_preserves_cost_group_and_switches_payer():
    """Raising Medicare eligibility age keeps medicaid_cost_group strictly
    invariant (AGED) while switching Medicaid from secondary Medicare wraparound
    to primary-payer aged coverage under 42 U.S.C. 1396a(a)(25)."""
    situation = {
        "people": {
            "senior_65": {
                "age": {2026: 65},
                "is_medicaid_eligible": {2026: True},
            }
        },
        "households": {"h": {"members": ["senior_65"], "state_code": {2026: "TX"}}},
    }
    reform = Reform.from_dict(
        {"gov.hhs.medicare.eligibility.min_age": {"2026-01-01.2026-12-31": 67}},
        country_id="us",
    )
    baseline = Simulation(situation=situation)
    reformed = Simulation(situation=situation, reform=reform)

    assert (
        str(baseline.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "AGED"
    )
    assert (
        str(reformed.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "AGED"
    )
    assert baseline.calculate("medicare_enrolled", 2026)[0]
    assert not reformed.calculate("medicare_enrolled", 2026)[0]

    base_cost = float(baseline.calculate("medicaid_cost", 2026)[0])
    ref_cost = float(reformed.calculate("medicaid_cost", 2026)[0])
    expected_dual = PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums(
        "2026-01-01"
    ) + PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound("2026-01-01") * (
        PER_ENROLLEE.total.TX("2026-01-01") / PER_ENROLLEE.national.total("2026-01-01")
    )
    expected_aged_primary = PER_ENROLLEE.aged.TX(
        "2026-01-01"
    ) * PER_ENROLLEE.aged_non_institutional_factor("2026-01-01")
    assert base_cost == pytest.approx(expected_dual, rel=1e-6)
    assert ref_cost == pytest.approx(expected_aged_primary, rel=1e-6)
    assert ref_cost > base_cost


# --- 3. Issue #10778: Eligibility-group & non-LTSS Medicare dual differentiation ---


def test_group_and_non_ltss_dual_differentiation_in_nj():
    """Issue #10778: child, parent, childless adult, disabled 17yo SSI child,
    aged without Medicare, community non-LTSS Medicare duals (65+ and <65 SSDI),
    and institutional LTSS resident."""
    names = [
        "child_10",
        "disabled_17_ssi",
        "parent_35",
        "adult_40",
        "aged_non_medicare_70",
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
                "aged_non_medicare_70": {
                    "age": {2023: 70},
                    "immigration_status_str": {2023: "LEGAL_PERMANENT_RESIDENT"},
                    "years_since_us_entry": {2023: 2},
                    "medicare_quarters_of_coverage": {2023: 0},
                },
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
        "DISABLED",
        "ADULT_PARENT_OR_PREGNANT",
        "ADULT_OTHER",
        "AGED",
        "AGED",
        "DISABLED",
        "LTSS",
    ]
    # NJ FY 2023 primary-source bounds & exact differentiation.
    assert costs[0] == pytest.approx(4_203.07, rel=1e-5)  # NJ child
    assert costs[1] == pytest.approx(38_687.91 * 0.89, rel=1e-5)  # NJ disabled non-inst
    assert costs[2] == pytest.approx(7_350.98, rel=1e-5)  # NJ parent
    assert costs[3] == pytest.approx(7_248.30, rel=1e-5)  # NJ expansion adult
    assert costs[4] == pytest.approx(28_649.62 * 0.52, rel=1e-5)  # NJ aged non-Medicare
    # Community non-LTSS Medicare duals (~$6,959 in FY 2023 NJ, NOT $20k-$28k!).
    expected_nj_dual = 1_839.0 + (4_459.26 * (14_580.0 / 13_689.0)) * (
        10_627.53 / 9_859.23
    )
    assert costs[5] == pytest.approx(expected_nj_dual, rel=1e-5)
    assert costs[6] == pytest.approx(costs[5], rel=1e-6)
    # Institutional LTSS resident gets institutional rate (~$65.8k in FY 2023 NJ).
    assert costs[7] > 60_000


def test_hcbs_ltss_requires_service_receipt_and_setting_alone_never_overrides():
    """medicaid_ltss_setting alone selects an LTSS financial screen and does NOT
    establish service receipt. Actual HCBS LTSS (receives_medicaid_long_term_care_services
    + medicaid_ltss_setting == HCBS) classifies as HCBS_LTSS ($54,043 * state_ratio),
    an institutional facility stay takes precedence as LTSS, and explicit non-receipt
    (or omitted receipt without facility stay) stays non-LTSS even when HCBS or
    INSTITUTIONAL setting is supplied."""
    names = [
        "hcbs_with_receipt",
        "hcbs_plus_inst_screen_no_facility",
        "hcbs_explicit_non_receipt",
        "inst_setting_explicit_non_receipt",
        "both_facility_and_hcbs",
    ]
    sim = Simulation(
        situation={
            "people": {
                "hcbs_with_receipt": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {"2026-01": "HCBS"},
                    "receives_medicaid_long_term_care_services": {2026: True},
                },
                "hcbs_plus_inst_screen_no_facility": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {
                        "2026-04": "HCBS",
                        "2026-05": "INSTITUTIONAL",
                    },
                    "receives_medicaid_long_term_care_services": {2026: True},
                },
                "hcbs_explicit_non_receipt": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {"2026-04": "HCBS"},
                    "receives_medicaid_long_term_care_services": {2026: False},
                },
                "inst_setting_explicit_non_receipt": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {"2026-04": "INSTITUTIONAL"},
                    "receives_medicaid_long_term_care_services": {2026: False},
                },
                "both_facility_and_hcbs": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {"2026-01": "HCBS"},
                    "is_in_medicaid_facility": {"2026-06": True},
                    "receives_medicaid_long_term_care_services": {2026: True},
                },
            },
            "tax_units": {f"tu{i}": {"members": [n]} for i, n in enumerate(names)},
            "families": {f"f{i}": {"members": [n]} for i, n in enumerate(names)},
            "spm_units": {f"s{i}": {"members": [n]} for i, n in enumerate(names)},
            "households": {"h": {"members": names, "state_code": {2026: "TX"}}},
        }
    )
    groups = [
        str(g) for g in sim.calculate("medicaid_cost_group", 2026, decode_enums=True)
    ]
    costs = sim.calculate("medicaid_cost_if_enrolled", 2026)

    assert groups == ["HCBS_LTSS", "HCBS_LTSS", "AGED", "AGED", "LTSS"]
    tx_ratio = PER_ENROLLEE.total.TX("2026-01-01") / PER_ENROLLEE.national.total(
        "2026-01-01"
    )
    expected_hcbs = PER_ENROLLEE.hcbs_ltss("2026-01-01") * tx_ratio
    expected_inst = PER_ENROLLEE.institutional_ltss("2026-01-01") * tx_ratio
    expected_dual = (
        PER_ENROLLEE.medicare_dual_non_ltss.medicare_premiums("2026-01-01")
        + PER_ENROLLEE.medicare_dual_non_ltss.acute_wraparound("2026-01-01") * tx_ratio
    )
    assert float(costs[0]) == pytest.approx(expected_hcbs, rel=1e-5)
    assert float(costs[1]) == pytest.approx(expected_hcbs, rel=1e-5)
    assert float(costs[2]) == pytest.approx(expected_dual, rel=1e-5)
    assert float(costs[3]) == pytest.approx(expected_dual, rel=1e-5)
    assert float(costs[4]) == pytest.approx(expected_inst, rel=1e-5)

    # Also verify omitted receives_medicaid_long_term_care_services with HCBS setting alone stays non-LTSS.
    sim_omitted = Simulation(
        situation={
            "people": {
                "screen_only": {
                    "age": {2026: 72},
                    "is_medicaid_eligible": {2026: True},
                    "medicaid_ltss_setting": {"2026-04": "HCBS"},
                }
            },
            "households": {
                "h": {"members": ["screen_only"], "state_code": {2026: "TX"}}
            },
        }
    )
    assert (
        str(sim_omitted.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
        == "AGED"
    )
    assert float(
        sim_omitted.calculate("medicaid_cost_if_enrolled", 2026)[0]
    ) == pytest.approx(expected_dual, rel=1e-5)


def test_nonresident_parent_id_preserves_resident_caretaker_and_explicit_roles_respect_links():
    """A nonresident parent_1_id on a minor living with an aunt preserves the
    resident aunt's ADULT_PARENT_OR_PREGNANT classification, whereas a
    co-resident parent_1_id assigns caretaker status only to the linked parent
    even when explicit tax_unit_role_input names the aunt as HEAD."""
    sim = Simulation(
        situation={
            "people": {
                "aunt_caretaker": {"person_id": {2026: 1}, "age": {2026: 35}},
                "niece_nonres_parent": {
                    "person_id": {2026: 2},
                    "age": {2026: 8},
                    "parent_1_id": {2026: 999},
                },
                "mother": {"person_id": {2026: 10}, "age": {2026: 34}},
                "aunt_other": {"person_id": {2026: 11}, "age": {2026: 40}},
                "child_with_mother": {
                    "person_id": {2026: 12},
                    "age": {2026: 8},
                    "parent_1_id": {2026: 10},
                },
                "aunt_explicit_head": {
                    "person_id": {2026: 20},
                    "age": {2026: 42},
                    "tax_unit_role_input": {2026: "HEAD"},
                },
                "mother_explicit_dep": {
                    "person_id": {2026: 21},
                    "age": {2026: 30},
                    "tax_unit_role_input": {2026: "DEPENDENT"},
                },
                "child_linked_explicit": {
                    "person_id": {2026: 22},
                    "age": {2026: 7},
                    "parent_1_id": {2026: 21},
                    "tax_unit_role_input": {2026: "DEPENDENT"},
                },
            },
            "tax_units": {
                "tu_aunt": {"members": ["aunt_caretaker", "niece_nonres_parent"]},
                "tu_mother": {"members": ["mother", "aunt_other", "child_with_mother"]},
                "tu_explicit": {
                    "members": [
                        "aunt_explicit_head",
                        "mother_explicit_dep",
                        "child_linked_explicit",
                    ]
                },
            },
            "families": {
                "f1": {"members": ["aunt_caretaker", "niece_nonres_parent"]},
                "f2": {"members": ["mother", "aunt_other", "child_with_mother"]},
                "f3": {
                    "members": [
                        "aunt_explicit_head",
                        "mother_explicit_dep",
                        "child_linked_explicit",
                    ]
                },
            },
            "spm_units": {
                "s1": {"members": ["aunt_caretaker", "niece_nonres_parent"]},
                "s2": {"members": ["mother", "aunt_other", "child_with_mother"]},
                "s3": {
                    "members": [
                        "aunt_explicit_head",
                        "mother_explicit_dep",
                        "child_linked_explicit",
                    ]
                },
            },
            "households": {
                "h1": {
                    "members": ["aunt_caretaker", "niece_nonres_parent"],
                    "state_code": {2026: "TX"},
                },
                "h2": {
                    "members": ["mother", "aunt_other", "child_with_mother"],
                    "state_code": {2026: "TX"},
                },
                "h3": {
                    "members": [
                        "aunt_explicit_head",
                        "mother_explicit_dep",
                        "child_linked_explicit",
                    ],
                    "state_code": {2026: "WA"},
                },
            },
        }
    )
    groups = [
        str(g) for g in sim.calculate("medicaid_cost_group", 2026, decode_enums=True)
    ]
    assert groups == [
        "ADULT_PARENT_OR_PREGNANT",
        "CHILD",
        "ADULT_PARENT_OR_PREGNANT",
        "ADULT_OTHER",
        "CHILD",
        "ADULT_OTHER",
        "ADULT_PARENT_OR_PREGNANT",
        "CHILD",
    ]


# --- 4. Non-expansion states & Vermont fallback ---


@pytest.mark.parametrize("state", sorted(FY2024_NON_EXPANSION_STATES | {"VT"}))
def test_non_expansion_states_and_vermont_produce_valid_positive_adult_costs(state):
    sim = Simulation(
        situation={
            "people": {
                "child": {"age": {2026: 10}},
                "adult": {"age": {2026: 40}},
                "disabled": {
                    "age": {2026: 40},
                    "meets_ssi_disability_criteria": {2026: True},
                },
                "aged_non_medicare": {
                    "age": {2026: 70},
                    "immigration_status_str": {2026: "LEGAL_PERMANENT_RESIDENT"},
                    "years_since_us_entry": {2026: 2},
                    "medicare_quarters_of_coverage": {2026: 0},
                },
                "dual": {"age": {2026: 70}},
            },
            "tax_units": {
                "tu1": {"members": ["child"]},
                "tu2": {"members": ["adult"]},
                "tu3": {"members": ["disabled"]},
                "tu4": {"members": ["aged_non_medicare"]},
                "tu5": {"members": ["dual"]},
            },
            "households": {
                "h": {
                    "members": [
                        "child",
                        "adult",
                        "disabled",
                        "aged_non_medicare",
                        "dual",
                    ],
                    "state_code": {2026: state},
                }
            },
        }
    )
    assert (
        str(sim.calculate("medicaid_cost_group", 2026, decode_enums=True)[2])
        == "DISABLED"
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


# --- 6. Issue #8669: Dataset mode, NY/VT freezing, zero-index & chunking ---


def test_dataset_mode_reform_expansion_freezes_baseline_relative_index():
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
    reformed.set_input("medicaid_enrolled", 2026, [True, True])
    ref_costs = reformed.calculate("medicaid_cost", 2026)

    assert float(ref_costs[0]) == pytest.approx(float(base_costs[0]), rel=1e-6)
    assert float(ref_costs[1]) == pytest.approx(float(base_costs[0]) * 3.0, rel=1e-6)


@pytest.mark.parametrize("branch_name", ["named_reform", "baseline"])
def test_named_reform_branch_freezes_relative_index_for_incumbents(branch_name):
    """Named branches created via get_branch(..., clone_system=True) + apply_reform
    (including one named 'baseline' on an unreformed root) have parent_branch
    rather than simulation.baseline and must still freeze the incumbent's
    baseline relative index (1.0, not 0.5)."""
    situation = {
        "people": {
            "incumbent": {
                "age": {2026: 30},
                "employment_income": {2026: 10_000},
                "medicaid_slcsp_cost_index": {2026: 100.0},
            },
            "new_enrollee": {
                "age": {2026: 55},
                "employment_income": {2026: 30_000},
                "medicaid_slcsp_cost_index": {2026: 300.0},
            },
        },
        "tax_units": {
            "tu1": {"members": ["incumbent"]},
            "tu2": {"members": ["new_enrollee"]},
        },
        "families": {
            "f1": {"members": ["incumbent"]},
            "f2": {"members": ["new_enrollee"]},
        },
        "spm_units": {
            "s1": {"members": ["incumbent"]},
            "s2": {"members": ["new_enrollee"]},
        },
        "households": {
            "h1": {
                "members": ["incumbent"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 1_000.0},
            },
            "h2": {
                "members": ["new_enrollee"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 1_000.0},
            },
        },
    }
    reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.categories.adult.income_limit.CA": {
                "2026-01-01.2026-12-31": 2.5
            }
        },
        country_id="us",
    )

    base = Simulation(situation=situation)
    base.is_over_dataset = True

    branch = base.get_branch(branch_name, clone_system=True)
    branch.is_over_dataset = True
    branch.apply_reform(reform)

    assert branch.baseline is None
    assert branch.parent_branch is base
    assert list(base.calculate("medicaid_enrolled", 2026)) == [True, False]
    assert list(branch.calculate("medicaid_enrolled", 2026)) == [True, True]

    base_cost = float(base.calculate("medicaid_cost", 2026)[0])
    branch_rel = branch.calculate("medicaid_slcsp_relative_cost_index", 2026)
    branch_costs = branch.calculate("medicaid_cost", 2026)
    np.testing.assert_allclose(branch_rel, [1.0, 3.0], rtol=1e-6)
    assert float(branch_costs[0]) == pytest.approx(base_cost, rel=1e-6)
    assert float(branch_costs[1]) == pytest.approx(base_cost * 3.0, rel=1e-6)


def test_subsampled_named_reform_branch_aligns_baseline_relative_index():
    """Subsampling a named reform branch must align frozen baseline relative
    indices by person_id without raising a length-mismatch error."""
    hh_ids = np.asarray([10, 20, 30])
    person = pd.DataFrame(
        {
            "person_id": [101, 202, 303],
            "age": [30, 40, 50],
            "medicaid_slcsp_cost_index": [100.0, 200.0, 300.0],
            "medicaid_enrolled": [True, True, True],
        }
    )
    for entity in US_ENTITIES:
        if entity != "person":
            person[f"person_{entity}_id"] = hh_ids
    tables = {"person": person}
    for entity in US_ENTITIES:
        if entity != "person":
            tables[entity] = pd.DataFrame({f"{entity}_id": hh_ids})
    tables["household"]["household_weight"] = [1_000.0, 1_000.0, 1_000.0]
    tables["household"]["state_fips"] = [6, 6, 6]
    ds = USSingleYearDataset(**tables, time_period=2026)

    base = Microsimulation(dataset=ds)
    base_rel = np.asarray(
        base.calculate("medicaid_slcsp_relative_cost_index", 2026, use_weights=False)
    )
    base_cost = np.asarray(base.calculate("medicaid_cost", 2026, use_weights=False))
    base_ids = np.asarray(base.populations["person"].ids)

    branch = base.get_branch("sub_reform", clone_system=True)
    branch.subsample(n=1, seed=1)
    branch_ids = np.asarray(branch.populations["person"].ids)
    assert len(branch_ids) == 1

    branch_rel = np.asarray(
        branch.calculate("medicaid_slcsp_relative_cost_index", 2026, use_weights=False)
    )
    branch_cost = np.asarray(branch.calculate("medicaid_cost", 2026, use_weights=False))
    matched_idx = int(np.where(base_ids == branch_ids[0])[0][0])
    assert branch_rel.shape == (1,)
    assert float(branch_rel[0]) == pytest.approx(float(base_rel[matched_idx]), rel=1e-6)
    assert float(branch_cost[0]) == pytest.approx(
        float(base_cost[matched_idx]), rel=1e-6
    )


def test_calculate_chunked_exports_medicaid_aggregate_and_baseline_reader_contracts():
    assert "medicaid_slcsp_relative_cost_index" in POPULATION_AGGREGATE_VARIABLES
    assert "medicaid_slcsp_relative_cost_index" in STATE_AGGREGATE_VARIABLES
    assert "medicaid_slcsp_relative_cost_index" in BASELINE_BRANCH_READER_VARIABLES


@pytest.mark.parametrize("state", ["NY", "VT"])
def test_ny_and_vt_enrollment_reform_freezes_family_tier_numerator(state):
    """In NY and VT, medicaid_slcsp_family_tier_person_share depends on
    medicaid_enrolled count in the tax unit. With two parents in the same
    (state, ADULT_PARENT_OR_PREGNANT) cell having distinct baseline family-tier
    shares (so baseline relative indices are != 1.0), enrolling parent1's child
    on a reform branch lowers parent1's raw medicaid_slcsp_cost_index; freezing
    medicaid_slcsp_relative_cost_index keeps both parents' non-unit relative
    indices and costs strictly invariant and gives the newly enrolled empty-cell
    child an exact 1.0x relative index."""
    situation = {
        "people": {
            "parent1": {
                "age": {2026: 35},
                "is_medicaid_eligible": {2026: True},
            },
            "child1": {
                "age": {2026: 8},
                "is_medicaid_eligible": {2026: False},
            },
            "parent2": {
                "age": {2026: 35},
                "is_pregnant": {2026: True},
                "is_medicaid_eligible": {2026: True},
            },
            "spouse2": {
                "age": {2026: 35},
                "is_pregnant": {2026: True},
                "is_medicaid_eligible": {2026: True},
            },
        },
        "tax_units": {
            "tu1": {"members": ["parent1", "child1"]},
            "tu2": {"members": ["parent2", "spouse2"]},
        },
        "families": {
            "f1": {"members": ["parent1", "child1"]},
            "f2": {"members": ["parent2", "spouse2"]},
        },
        "spm_units": {
            "s1": {"members": ["parent1", "child1"]},
            "s2": {"members": ["parent2", "spouse2"]},
        },
        "households": {
            "h1": {
                "members": ["parent1", "child1"],
                "state_code": {2026: state},
                "household_weight": {2026: 1_000.0},
            },
            "h2": {
                "members": ["parent2", "spouse2"],
                "state_code": {2026: state},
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

    base_raw = np.asarray(
        reformed.baseline.calculate("medicaid_slcsp_cost_index", 2026)
    )
    base_rel = np.asarray(
        reformed.baseline.calculate("medicaid_slcsp_relative_cost_index", 2026)
    )
    base_costs = np.asarray(reformed.baseline.calculate("medicaid_cost", 2026))
    # Verify non-trivial baseline dispersion in NY/VT: parent1 is solo (1.0 share)
    # while parent2/spouse2 share a couple tier; wait -- NY/VT couple tier is 2x
    # individual, so also verify parent1's raw index changes when child1 enrolls.
    reformed.set_input("medicaid_enrolled", 2026, [True, True, True, True])
    ref_raw = np.asarray(reformed.calculate("medicaid_slcsp_cost_index", 2026))
    ref_rel = np.asarray(reformed.calculate("medicaid_slcsp_relative_cost_index", 2026))
    ref_costs = np.asarray(reformed.calculate("medicaid_cost", 2026))

    # Confirm the reform genuinely changes parent1's raw family-tier index
    # (NY parent+child tier drops share by 15%; VT drops share by 3.5%), so an
    # unfrozen relative index would shift parent1 downward and parent2 upward,
    # failing the equality assertions below.
    assert ref_raw[0] < base_raw[0] * 0.98
    np.testing.assert_allclose(ref_rel, base_rel, rtol=1e-6)
    assert float(ref_costs[0]) == pytest.approx(float(base_costs[0]), rel=1e-6)
    assert float(ref_costs[2]) == pytest.approx(float(base_costs[2]), rel=1e-6)
    # Child cell had zero baseline enrollees, so newly enrolled child gets 1.0x anchor.
    assert float(ref_rel[1]) == pytest.approx(1.0, rel=1e-6)
    p = PER_ENROLLEE
    state_child = getattr(p.child, state)("2026-01-01")
    expected_child = (
        state_child
        if state_child > 0
        else p.national.child("2026-01-01")
        * (getattr(p.total, state)("2026-01-01") / p.national.total("2026-01-01"))
    )
    assert float(ref_costs[1]) == pytest.approx(expected_child, rel=1e-6)


@pytest.mark.parametrize(
    "indices,expected_rel",
    [
        ([0.0, 100.0], [1.0, 1.0]),
        ([0.0, 100.0, 300.0], [1.0, 0.5, 1.5]),
        ([0.0, 0.0], [1.0, 1.0]),
    ],
)
def test_zero_slcsp_index_recovers_exact_anchor_and_preserves_weight_linearity(
    indices, expected_rel
):
    """Zero-index enrollees receive relative index 1.0 and are excluded from the
    positive-index cell mean so weighted mean cost equals the exact anchor. When
    medicaid_slcsp_relative_cost_index is stored, reweighting peers changes
    missing-index enrollees' costs by $0.00 (#8669)."""
    n = len(indices)
    names = [f"p{i}" for i in range(n)]
    situation = {
        "people": {
            name: {
                "age": {2026: 35},
                "medicaid_slcsp_cost_index": {2026: idx},
                "medicaid_enrolled": {2026: True},
            }
            for name, idx in zip(names, indices)
        },
        "tax_units": {f"tu{i}": {"members": [name]} for i, name in enumerate(names)},
        "families": {f"f{i}": {"members": [name]} for i, name in enumerate(names)},
        "spm_units": {f"s{i}": {"members": [name]} for i, name in enumerate(names)},
        "households": {
            f"h{i}": {"members": [name], "state_code": {2026: "CA"}}
            for i, name in enumerate(names)
        },
    }
    sim_a = Simulation(situation=situation)
    sim_a.is_over_dataset = True
    sim_a.set_input("person_weight", 2026, [1_000.0] * n)
    stored_rel = sim_a.calculate("medicaid_slcsp_relative_cost_index", 2026)
    costs_a = sim_a.calculate("medicaid_cost_if_enrolled", 2026)

    np.testing.assert_allclose(stored_rel, expected_rel, rtol=1e-6)
    # Weighted mean across all enrollees (including zero-index) equals exact anchor.
    expected_ca_adult = PER_ENROLLEE.new_adult.CA("2026-01-01")
    assert float(np.mean(costs_a)) == pytest.approx(expected_ca_adult, rel=1e-6)

    # Reweight peers drastically with stored medicaid_slcsp_relative_cost_index:
    # every enrollee (including raw index == 0) keeps exact same cost.
    sim_b = Simulation(situation=situation)
    sim_b.is_over_dataset = True
    new_weights = [5_000.0 if i == 0 else 100.0 * (i + 1) for i in range(n)]
    sim_b.set_input("person_weight", 2026, new_weights)
    sim_b.set_input("medicaid_slcsp_relative_cost_index", 2026, stored_rel)
    costs_b = sim_b.calculate("medicaid_cost_if_enrolled", 2026)
    np.testing.assert_allclose(costs_b, costs_a, rtol=0, atol=1e-6)


def test_calculate_chunked_rejects_unstored_and_matches_full_dataset_when_stored():
    """End-to-end #8669 contract: calculate_chunked rejects unstored
    medicaid_slcsp_relative_cost_index and reproduces full-dataset medicaid_cost
    bit-for-bit once medicaid_slcsp_relative_cost_index is stored on the dataset."""
    hh_ids = np.asarray([10, 20])
    mu_ids = np.asarray([101, 102, 201, 202])
    person = pd.DataFrame(
        {
            "person_id": [1, 2, 3, 4],
            "age": [30, 50, 35, 55],
            "medicaid_slcsp_cost_index": [0.0, 100.0, 200.0, 300.0],
            "medicaid_enrolled": [True, True, True, True],
            "person_marital_unit_id": mu_ids,
        }
    )
    for entity in US_ENTITIES:
        if entity not in ("person", "marital_unit"):
            person[f"person_{entity}_id"] = np.repeat(hh_ids, 2)
    tables = {"person": person}
    for entity in US_ENTITIES:
        if entity not in ("person", "marital_unit"):
            tables[entity] = pd.DataFrame({f"{entity}_id": hh_ids})
    tables["marital_unit"] = pd.DataFrame({"marital_unit_id": mu_ids})
    tables["household"]["household_weight"] = [1_000.0, 2_000.0]
    tables["household"]["state_fips"] = [6, 6]
    ds = USSingleYearDataset(**tables, time_period=2026)

    with pytest.raises(ValueError, match="medicaid_slcsp_relative_cost_index"):
        calculate_chunked(
            lambda chunk: Microsimulation(dataset=chunk),
            ["medicaid_cost"],
            2026,
            2,
            dataset=ds,
        )

    full = Microsimulation(dataset=ds)
    rel = np.asarray(
        full.calculate("medicaid_slcsp_relative_cost_index", 2026, use_weights=False)
    )
    full_cost = np.asarray(full.calculate("medicaid_cost", 2026, use_weights=False))
    full_sum = float(full.calculate("medicaid_cost", 2026).sum())

    ds_stored = ds.copy()
    ds_stored.person["medicaid_slcsp_relative_cost_index"] = rel
    chunked = calculate_chunked(
        lambda chunk: Microsimulation(dataset=chunk),
        ["medicaid_cost"],
        2026,
        2,
        dataset=ds_stored,
    )
    np.testing.assert_allclose(
        chunked.entities["person"]["medicaid_cost"].to_numpy(), full_cost, rtol=1e-12
    )
    assert chunked.weighted_sums["medicaid_cost"] == pytest.approx(full_sum, rel=1e-12)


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


# --- 7. medicaid_per_enrollee override preservation, horizons & validation ---


PER_ENROLLEE_CALCULATION = metadata_in_file(
    "calibration/gov/hhs/medicaid/per_enrollee/national/child.yaml"
)["calculated"]


def _minimal_per_enrollee_tree(
    child_nj=None,
    nhe_pc=None,
    medicaid_pe=None,
    first_year=2022,
    last_year=2027,
):
    """A small tree of per-enrollee benchmarks, each calculated from
    ``first_year`` through ``last_year`` as the files state, grown."""
    calculation = {
        **PER_ENROLLEE_CALCULATION,
        "arguments": {"first_year": first_year, "last_year": last_year},
    }

    def benchmark(values):
        return {"values": values, "metadata": {"calculated": calculation}}

    return grown(_per_enrollee_data(child_nj, nhe_pc, medicaid_pe, benchmark))


def _per_enrollee_data(child_nj, nhe_pc, medicaid_pe, benchmark):
    return tree_from_data(
        {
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
                                    "2028-01-01": 14_266.0,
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
                                    "2028-01-01": 19_129.0,
                                }
                            },
                        },
                        "medicaid": {
                            "per_enrollee": {
                                "child": {
                                    "NJ": benchmark(child_nj or {"2023-01-01": 4_200.0})
                                },
                                "other_adult": {
                                    "NJ": benchmark({"2023-01-01": 7_350.0})
                                },
                                "new_adult": {"NJ": benchmark({"2023-01-01": 7_250.0})},
                                "disabled": {"NJ": benchmark({"2023-01-01": 38_700.0})},
                                "aged": {"NJ": benchmark({"2023-01-01": 28_650.0})},
                                "total": {"NJ": benchmark({"2023-01-01": 10_600.0})},
                                "national": {
                                    "child": benchmark({"2023-01-01": 4_057.0}),
                                    "other_adult": benchmark({"2023-01-01": 6_817.0}),
                                    "new_adult": benchmark({"2023-01-01": 8_099.0}),
                                    "disabled": benchmark({"2023-01-01": 30_436.0}),
                                    "aged": benchmark({"2023-01-01": 26_484.0}),
                                    "total": benchmark({"2023-01-01": 9_859.0}),
                                },
                                "disabled_non_institutional_factor": {
                                    "values": {"2022-01-01": 0.89}
                                },
                                "aged_non_institutional_factor": {
                                    "values": {"2022-01-01": 0.52}
                                },
                                "medicare_dual_non_ltss": {
                                    "medicare_premiums": benchmark(
                                        {"2023-01-01": 1_839.0}
                                    ),
                                    "acute_wraparound": benchmark(
                                        {"2022-01-01": 4_459.26}
                                    ),
                                },
                                "institutional_ltss": benchmark(
                                    {"2023-01-01": 61_030.0}
                                ),
                                "hcbs_ltss": benchmark({"2023-01-01": 53_526.0}),
                            }
                        },
                    }
                }
            }
        }
    )


def test_medicaid_per_enrollee_preserves_overrides_and_backfills():
    tree = _minimal_per_enrollee_tree(
        child_nj={"2023-01-01": 4_200.0, "2026-01-01": 6_000.0}
    )
    ch = tree.calibration.gov.hhs.medicaid.per_enrollee.child.NJ
    assert ch("2022-01-01") == pytest.approx(4_200.0 * (13_689.0 / 14_580.0))
    assert ch("2023-01-01") == 4_200.0
    assert ch("2024-01-01") == pytest.approx(4_200.0 * (15_474.0 / 14_580.0))
    assert ch("2025-01-01") == pytest.approx(4_200.0 * (16_486.0 / 14_580.0))
    assert ch("2026-01-01") == 6_000.0
    assert ch("2027-01-01") == pytest.approx(6_000.0 * (13_730.0 / 13_082.0))
    # Dimensionless factors untouched.
    assert (
        tree.calibration.gov.hhs.medicaid.per_enrollee.disabled_non_institutional_factor(
            "2027-01-01"
        )
        == 0.89
    )
    assert (
        tree.calibration.gov.hhs.medicaid.per_enrollee.aged_non_institutional_factor(
            "2027-01-01"
        )
        == 0.52
    )


def test_medicaid_per_enrollee_custom_horizons_do_not_write_outside_or_gap():
    # Case 1: first_year=2025 with a 2023 anchor must NOT write a 2024 entry.
    tree_late = _minimal_per_enrollee_tree(
        child_nj={"2023-01-01": 4_200.0}, first_year=2025
    )
    ch_late = tree_late.calibration.gov.hhs.medicaid.per_enrollee.child.NJ
    written_dates = {v.instant_str for v in ch_late.values_list}
    assert "2024-01-01" not in written_dates
    assert {"2023-01-01", "2025-01-01", "2026-01-01", "2027-01-01"} <= written_dates
    assert ch_late("2025-01-01") == pytest.approx(4_200.0 * (16_486.0 / 14_580.0))

    # Case 2: last_year=2026 with the earliest authored entry on 2027-07-01
    # must NOT insert a 2027-01-01 None gap, and running through 2028 grows
    # 2028 from the mid-year entry.
    tree_future = _minimal_per_enrollee_tree(
        child_nj={"2027-07-01": 5_000.0}, first_year=2024, last_year=2026
    )
    ch_future = tree_future.calibration.gov.hhs.medicaid.per_enrollee.child.NJ
    assert all(v.value is not None for v in ch_future.values_list)
    assert ch_future("2027-01-01") == pytest.approx(ch_future("2026-01-01"))
    assert ch_future("2027-07-01") == 5_000.0
    tree_2028 = _minimal_per_enrollee_tree(
        child_nj={"2027-07-01": 5_000.0}, first_year=2024, last_year=2028
    )
    ch_2028 = tree_2028.calibration.gov.hhs.medicaid.per_enrollee.child.NJ
    assert all(v.value is not None for v in ch_2028.values_list)
    assert ch_2028("2028-01-01") == pytest.approx(5_000.0 * (14_266.0 / 13_730.0))


def test_medicaid_per_enrollee_refuses_a_negative_authored_value():
    with pytest.raises(ValueError, match="non-negative"):
        _minimal_per_enrollee_tree(child_nj={"2023-01-01": -100.0})


def test_reform_branch_cannot_mutate_or_lock_baseline_relative_index():
    """Returning a copy from _align_baseline_values isolates the baseline's
    cached relative-index array from in-place branch writes and read-only locks."""
    situation = {
        "people": {
            "young": {
                "age": {2026: 25},
                "is_medicaid_eligible": {2026: True},
                "medicaid_slcsp_cost_index": {2026: 100.0},
            },
            "older": {
                "age": {2026: 55},
                "is_medicaid_eligible": {2026: True},
                "medicaid_slcsp_cost_index": {2026: 300.0},
            },
        },
        "tax_units": {"tu1": {"members": ["young"]}, "tu2": {"members": ["older"]}},
        "families": {"f1": {"members": ["young"]}, "f2": {"members": ["older"]}},
        "spm_units": {"s1": {"members": ["young"]}, "s2": {"members": ["older"]}},
        "households": {
            "h1": {
                "members": ["young"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 100.0},
            },
            "h2": {
                "members": ["older"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 100.0},
            },
        },
    }
    base = Simulation(situation=situation)
    base.is_over_dataset = True
    base_arr = base.calculate("medicaid_slcsp_relative_cost_index", 2026)
    np.testing.assert_allclose(base_arr, [0.5, 1.5], rtol=1e-6)

    branch = base.get_branch("reform", clone_system=True)
    branch_arr = branch.calculate("medicaid_slcsp_relative_cost_index", 2026)
    assert branch_arr is not base_arr
    assert not np.shares_memory(branch_arr, base_arr)

    branch_arr[0] = 999.0
    np.testing.assert_allclose(
        base.calculate("medicaid_slcsp_relative_cost_index", 2026),
        [0.5, 1.5],
        rtol=1e-6,
    )

    branch2 = base.get_branch("reform_ro", clone_system=True)
    branch2.calculate("medicaid_slcsp_relative_cost_index", 2026)
    branch2.make_read_only()
    assert base.get_array("medicaid_slcsp_relative_cost_index", 2026).flags.writeable


@pytest.mark.parametrize("trace", [False, True])
def test_nested_branch_reusing_default_name_does_not_raise_cycle_error(trace):
    """A nested branch named 'default' under a traced root with a cold index
    must resolve the baseline index without raising CycleError."""
    situation = {
        "people": {
            "young": {
                "age": {2026: 25},
                "is_medicaid_eligible": {2026: True},
                "medicaid_slcsp_cost_index": {2026: 100.0},
            },
            "older": {
                "age": {2026: 55},
                "is_medicaid_eligible": {2026: True},
                "medicaid_slcsp_cost_index": {2026: 300.0},
            },
        },
        "tax_units": {"tu1": {"members": ["young"]}, "tu2": {"members": ["older"]}},
        "families": {"f1": {"members": ["young"]}, "f2": {"members": ["older"]}},
        "spm_units": {"s1": {"members": ["young"]}, "s2": {"members": ["older"]}},
        "households": {
            "h1": {
                "members": ["young"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 100.0},
            },
            "h2": {
                "members": ["older"],
                "state_code": {2026: "CA"},
                "household_weight": {2026: 100.0},
            },
        },
    }
    root = Simulation(situation=situation, trace=trace)
    root.is_over_dataset = True
    child = root.get_branch("reform", clone_system=True)
    nested_default = child.get_branch("default", clone_system=True)

    rel = nested_default.calculate("medicaid_slcsp_relative_cost_index", 2026)
    np.testing.assert_allclose(rel, [0.5, 1.5], rtol=1e-6)
    assert root.tracer is nested_default.tracer if trace else True


def test_extend_single_year_dataset_drops_stored_relative_index_in_projected_years():
    """Stored medicaid_slcsp_relative_cost_index is exact-year and must stay
    in the base year while being dropped from projected years so future years
    recompute rather than carrying stale base-year indices forward."""
    import pandas as pd
    from types import SimpleNamespace
    from policyengine_us.data import USSingleYearDataset
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset

    source = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 2],
                "person_tax_unit_id": [1, 2],
                "person_family_id": [1, 2],
                "person_spm_unit_id": [1, 2],
                "person_marital_unit_id": [1, 2],
                "age": [25, 55],
                "medicaid_slcsp_relative_cost_index": [1.0, 3.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 100.0],
                "state_fips": [6, 6],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        time_period=2026,
    )
    extended = extend_single_year_dataset(
        source, end_year=2027, system=SimpleNamespace(variables={})
    )

    # Original and base year retain stored column intact.
    assert "medicaid_slcsp_relative_cost_index" in source.person.columns
    assert "medicaid_slcsp_relative_cost_index" in extended[2026].person.columns
    np.testing.assert_allclose(
        extended[2026].person["medicaid_slcsp_relative_cost_index"].values,
        [1.0, 3.0],
    )
    # Projected year drops it from both DataFrame and flattened .load().
    assert "medicaid_slcsp_relative_cost_index" not in extended[2027].person.columns
    assert "medicaid_slcsp_relative_cost_index" not in extended[2027].load()


def test_caretaker_fallback_respects_household_boundary_and_supplied_role_booleans():
    """Caretaker fallback must stay within the same household as the unlinked
    minor and honor explicitly supplied is_tax_unit_dependent / is_tax_unit_spouse
    inputs without ever reading formula-computed (parameter-dependent) caches."""
    # 1. Cross-household tax unit: unlinked minor lives in hh2, adult in hh1.
    cross_hh_sit = {
        "people": {
            "adult_hh1": {"age": {2026: 35}, "is_medicaid_eligible": {2026: True}},
            "minor_hh2": {"age": {2026: 10}, "is_medicaid_eligible": {2026: True}},
        },
        "tax_units": {"tu": {"members": ["adult_hh1", "minor_hh2"]}},
        "families": {
            "f1": {"members": ["adult_hh1"]},
            "f2": {"members": ["minor_hh2"]},
        },
        "spm_units": {
            "s1": {"members": ["adult_hh1"]},
            "s2": {"members": ["minor_hh2"]},
        },
        "households": {
            "hh1": {"members": ["adult_hh1"], "state_code": {2026: "CA"}},
            "hh2": {"members": ["minor_hh2"], "state_code": {2026: "CA"}},
        },
    }
    sim_cross = Simulation(situation=cross_hh_sit)
    groups_cross = list(
        sim_cross.calculate("medicaid_cost_group", 2026, decode_enums=True)
    )
    assert groups_cross == ["ADULT_OTHER", "CHILD"]
    # Adult in hh1 gets CA ADULT_OTHER ($9,548.57), not caretaker ($8,134.58).
    assert float(sim_cross.calculate("medicaid_cost", 2026)[0]) == pytest.approx(
        float(PER_ENROLLEE.new_adult.CA("2026-01-01")), rel=1e-6
    )

    # 2. Within one household: 60yo adult supplied as is_tax_unit_dependent must
    # NOT displace 30yo supplied is_tax_unit_spouse despite older age.
    supplied_roles_sit = {
        "people": {
            "head": {
                "age": {2026: 35},
                "is_tax_unit_dependent": {2026: False},
                "is_tax_unit_spouse": {2026: False},
            },
            "spouse": {
                "age": {2026: 30},
                "is_tax_unit_spouse": {2026: True},
                "is_tax_unit_dependent": {2026: False},
            },
            "elder_dep": {
                "age": {2026: 60},
                "is_tax_unit_dependent": {2026: True},
                "is_tax_unit_spouse": {2026: False},
            },
            "minor": {
                "age": {2026: 8},
                "is_tax_unit_dependent": {2026: True},
                "is_tax_unit_spouse": {2026: False},
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse", "elder_dep", "minor"]}},
        "families": {"f": {"members": ["head", "spouse", "elder_dep", "minor"]}},
        "spm_units": {"s": {"members": ["head", "spouse", "elder_dep", "minor"]}},
        "households": {
            "h": {
                "members": ["head", "spouse", "elder_dep", "minor"],
                "state_code": {2026: "CA"},
            }
        },
    }
    sim_roles = Simulation(situation=supplied_roles_sit)
    assert list(
        sim_roles.calculate("medicaid_cost_group", 2026, decode_enums=True)
    ) == [
        "ADULT_PARENT_OR_PREGNANT",
        "ADULT_PARENT_OR_PREGNANT",
        "ADULT_OTHER",
        "CHILD",
    ]

    # 3. Order-independence & policy-invariance when role booleans are NOT
    # supplied: pre-computing is_tax_unit_spouse under an IRS dependent-age
    # reform must NOT leak derived caches into medicaid_cost_group.
    unmarked_sit = {
        "people": {
            "adult": {"age": {2026: 45}},
            "student": {"age": {2026: 22}, "is_full_time_student": {2026: True}},
            "minor": {"age": {2026: 8}},
        },
        "tax_units": {"tu": {"members": ["adult", "student", "minor"]}},
        "families": {"f": {"members": ["adult", "student", "minor"]}},
        "spm_units": {"s": {"members": ["adult", "student", "minor"]}},
        "households": {
            "h": {
                "members": ["adult", "student", "minor"],
                "state_code": {2026: "CA"},
            }
        },
    }

    lower_student_age_reform = Reform.from_dict(
        {"gov.irs.dependent.ineligible_age.student": {"2026-01-01.2100-12-31": 21}},
        country_id="us",
    )

    sim_cold = Simulation(situation=unmarked_sit, reform=lower_student_age_reform)
    cold_groups = list(
        sim_cold.calculate("medicaid_cost_group", 2026, decode_enums=True)
    )

    sim_warm = Simulation(situation=unmarked_sit, reform=lower_student_age_reform)
    # Pre-compute IRS-parameter-dependent role variables before medicaid_cost_group.
    sim_warm.calculate("is_tax_unit_head", 2026)
    sim_warm.calculate("is_tax_unit_spouse", 2026)
    sim_warm.calculate("is_tax_unit_dependent", 2026)
    warm_groups = list(
        sim_warm.calculate("medicaid_cost_group", 2026, decode_enums=True)
    )

    assert cold_groups == ["ADULT_PARENT_OR_PREGNANT", "ADULT_OTHER", "CHILD"]
    assert warm_groups == cold_groups


# --- 8. Issue #12744: program disability and the flat DISABLED cell ---

# name: (state, valuation cell, enrolled, weight, raw SLCSP index, traits)
DISABLED_CELL_PEOPLE = {
    "nj_disabled_child": (
        "NJ",
        "DISABLED",
        True,
        1_000.0,
        100.0,
        {"age": 8, "meets_ssi_disability_criteria": True},
    ),
    "nj_disabled_young_adult": (
        "NJ",
        "DISABLED",
        True,
        2_000.0,
        200.0,
        {"age": 30, "is_blind": True},
    ),
    "nj_disabled_older_adult": (
        "NJ",
        "DISABLED",
        True,
        500.0,
        400.0,
        {
            "age": 60,
            "social_security_disability": 18_000,
            "months_receiving_social_security_disability": 6,
        },
    ),
    "ca_disabled_enrolled": (
        "CA",
        "DISABLED",
        True,
        700.0,
        350.0,
        {"age": 50, "meets_ssi_disability_criteria": True},
    ),
    "ca_disabled_not_enrolled": (
        "CA",
        "DISABLED",
        False,
        900.0,
        150.0,
        {"age": 20, "meets_ssi_disability_criteria": True},
    ),
    "nj_young_adult": ("NJ", "ADULT_OTHER", True, 1_000.0, 100.0, {"age": 25}),
    "nj_older_adult": ("NJ", "ADULT_OTHER", True, 3_000.0, 300.0, {"age": 60}),
    "nj_survey_disability": (
        "NJ",
        "ADULT_OTHER",
        True,
        500.0,
        200.0,
        {"age": 45, "is_disabled": True},
    ),
    "ca_child_without_index": ("CA", "CHILD", True, 800.0, 0.0, {"age": 5}),
    "ca_child": ("CA", "CHILD", True, 1_200.0, 120.0, {"age": 9}),
    "ca_teenager": ("CA", "CHILD", True, 600.0, 210.0, {"age": 17}),
    "nj_senior_dual": (
        "NJ",
        "MEDICARE_DUAL_NON_LTSS",
        True,
        1_500.0,
        390.0,
        {"age": 70},
    ),
    "nj_disability_dual": (
        "NJ",
        "MEDICARE_DUAL_NON_LTSS",
        True,
        500.0,
        230.0,
        {
            "age": 45,
            "social_security_disability": 18_000,
            "months_receiving_social_security_disability": 30,
        },
    ),
    "nj_facility_resident": (
        "NJ",
        "LTSS",
        True,
        400.0,
        390.0,
        {
            "age": 80,
            "receives_medicaid_long_term_care_services": True,
        },
    ),
    "nj_younger_facility_resident": (
        "NJ",
        "LTSS",
        True,
        200.0,
        180.0,
        {
            "age": 35,
            "meets_ssi_disability_criteria": True,
            "receives_medicaid_long_term_care_services": True,
        },
    ),
    "nj_younger_hcbs_user": (
        "NJ",
        "HCBS_LTSS",
        True,
        300.0,
        160.0,
        {
            "age": 25,
            "meets_ssi_disability_criteria": True,
            "receives_medicaid_long_term_care_services": True,
            "medicaid_ltss_setting": {"2026-01": "HCBS"},
        },
    ),
    "nj_older_hcbs_user": (
        "NJ",
        "HCBS_LTSS",
        True,
        600.0,
        370.0,
        {
            "age": 60,
            "meets_ssi_disability_criteria": True,
            "receives_medicaid_long_term_care_services": True,
            "medicaid_ltss_setting": {"2026-01": "HCBS"},
        },
    ),
    "nj_senior_without_medicare": (
        "NJ",
        "AGED",
        True,
        250.0,
        390.0,
        {
            "age": 70,
            "immigration_status_str": "LEGAL_PERMANENT_RESIDENT",
            "years_since_us_entry": 2,
            "medicare_quarters_of_coverage": 0,
        },
    ),
    "nj_senior_without_medicare_low_index": (
        "NJ",
        "AGED",
        True,
        350.0,
        310.0,
        {
            "age": 70,
            "immigration_status_str": "LEGAL_PERMANENT_RESIDENT",
            "years_since_us_entry": 2,
            "medicare_quarters_of_coverage": 0,
        },
    ),
    "nj_younger_parent": (
        "NJ",
        "ADULT_PARENT_OR_PREGNANT",
        True,
        900.0,
        140.0,
        {"age": 28, "is_parent": True},
    ),
    "nj_older_parent": (
        "NJ",
        "ADULT_PARENT_OR_PREGNANT",
        True,
        450.0,
        260.0,
        {"age": 50, "is_parent": True},
    ),
}


def _disabled_cell_situation(extra_inputs=None):
    """Each person of DISABLED_CELL_PEOPLE alone in a household. A trait is an
    annual value, or a dictionary of values by period."""
    year = 2026
    people = {}
    households = {}
    for name, (
        state,
        _,
        enrolled,
        weight,
        index,
        traits,
    ) in DISABLED_CELL_PEOPLE.items():
        people[name] = {
            **{
                variable: value if isinstance(value, dict) else {year: value}
                for variable, value in traits.items()
            },
            "medicaid_enrolled": {year: enrolled},
            "medicaid_slcsp_cost_index": {year: index},
            **{
                variable: {year: values[name]}
                for variable, values in (extra_inputs or {}).items()
            },
        }
        households[f"household_{name}"] = {
            "members": [name],
            "state_code": {year: state},
            "household_weight": {year: weight},
        }
    units = {name: {"members": [name]} for name in people}
    return {
        "people": people,
        "tax_units": units,
        "families": units,
        "spm_units": units,
        "marital_units": units,
        "households": households,
    }


def _expected_relative_index():
    """Raw index over the cell's enrollment-weighted mean of positive indices,
    computed from the table above; 1 for DISABLED and for a zero raw index."""
    totals = {}
    for state, cell, enrolled, weight, index, _ in DISABLED_CELL_PEOPLE.values():
        if enrolled and index > 0:
            weighted, weights = totals.get((state, cell), (0.0, 0.0))
            totals[(state, cell)] = (weighted + weight * index, weights + weight)
    expected = []
    for state, cell, _, _, index, _ in DISABLED_CELL_PEOPLE.values():
        if cell == "DISABLED" or index == 0:
            expected.append(1.0)
        else:
            weighted, weights = totals[(state, cell)]
            expected.append(index / (weighted / weights))
    return np.array(expected)


def _disabled_anchor(state):
    return getattr(PER_ENROLLEE.disabled, state)(
        "2026-01-01"
    ) * PER_ENROLLEE.disabled_non_institutional_factor("2026-01-01")


def _dataset_mode_pair(situation, reform, route):
    """A baseline and a reform simulation in dataset mode, by either route."""
    if route == "constructor":
        reformed = Simulation(situation=situation, reform=reform)
        reformed.is_over_dataset = True
        reformed.baseline.is_over_dataset = True
        return reformed.baseline, reformed
    baseline = Simulation(situation=situation)
    baseline.is_over_dataset = True
    branch = baseline.get_branch("reform", clone_system=True)
    branch.apply_reform(reform)
    return baseline, branch


@pytest.mark.parametrize("route", ["constructor", "named_branch"])
@pytest.mark.parametrize(
    "medicare_months, switcher_name, gains_medicare",
    [(60, "nj_disability_dual", False), (3, "nj_disabled_older_adult", True)],
)
def test_disabled_cell_index_is_one_and_other_cells_keep_their_indices(
    route, medicare_months, switcher_name, gains_medicare
):
    """Every member of the DISABLED cell gets 1.0 at any age and raw index,
    while every other cell keeps the normalized index, and a reform keeps the
    baseline's index. Moving disability-based Medicare from 24 to 60 months
    moves one recipient from the Medicare dual cell to DISABLED: that person's
    frozen dual index must not reach the price. Moving it to 3 months moves
    another the other way, keeping the DISABLED cell's 1.0."""
    names = list(DISABLED_CELL_PEOPLE)
    cells = [cell for _, cell, *_ in DISABLED_CELL_PEOPLE.values()]
    move_medicare = Reform.from_dict(
        {
            "gov.hhs.medicare.eligibility.min_months_receiving_social_security_disability": {
                "2026-01-01.2026-12-31": medicare_months
            }
        },
        country_id="us",
    )
    baseline, reformed = _dataset_mode_pair(
        _disabled_cell_situation(), move_medicare, route
    )

    expected = _expected_relative_index()
    index = np.asarray(baseline.calculate("medicaid_slcsp_relative_cost_index", 2026))
    np.testing.assert_allclose(index, expected, rtol=1e-6)

    # The enrollment-weighted mean is 1 in every state and cell with enrollees.
    weights = np.array(
        [
            weight if enrolled else 0.0
            for _, _, enrolled, weight, *_ in DISABLED_CELL_PEOPLE.values()
        ]
    )
    state_cells = np.array(
        [f"{state} {cell}" for state, cell, *_ in DISABLED_CELL_PEOPLE.values()]
    )
    for state_cell in set(state_cells):
        members = state_cells == state_cell
        assert weights[members].sum() > 0, state_cell
        assert np.average(index[members], weights=weights[members]) == pytest.approx(
            1.0, rel=1e-6
        ), state_cell

    costs = np.asarray(baseline.calculate("medicaid_cost_if_enrolled", 2026))
    for name, cell, cost in zip(names, cells, costs):
        if cell == "DISABLED":
            anchor = _disabled_anchor(name[:2].upper())
            assert float(cost) == pytest.approx(anchor, rel=1e-6), name

    switcher = names.index(switcher_name)
    assert baseline.calculate("medicare_enrolled", 2026)[switcher] != gains_medicare
    assert reformed.calculate("medicare_enrolled", 2026)[switcher] == gains_medicare
    senior_dual = names.index("nj_senior_dual")
    dual_anchor = float(costs[senior_dual]) / expected[senior_dual]
    if not gains_medicare:
        assert expected[switcher] != pytest.approx(1.0, rel=0.1)
    np.testing.assert_allclose(
        reformed.calculate("medicaid_slcsp_relative_cost_index", 2026),
        expected,
        rtol=1e-6,
    )
    reformed_costs = np.asarray(reformed.calculate("medicaid_cost_if_enrolled", 2026))
    assert float(reformed_costs[switcher]) == pytest.approx(
        dual_anchor if gains_medicare else _disabled_anchor("NJ"), rel=1e-6
    )
    unmoved = np.arange(len(names)) != switcher
    np.testing.assert_array_equal(reformed_costs[unmoved], costs[unmoved])


class NoPolicyChange(Reform):
    def apply(self):
        pass


def test_older_stored_or_supplied_index_does_not_reprice_the_disabled_cell():
    """An index stored on a dataset replaces the variable's formula, and one
    supplied as a current-law value replaces the baseline's. Either can hold
    age-related values for the DISABLED cell from an earlier model version. The
    cell is still priced at its anchor, and everyone else at their own index."""
    names = list(DISABLED_CELL_PEOPLE)
    in_disabled_cell = np.array(
        [cell == "DISABLED" for _, cell, *_ in DISABLED_CELL_PEOPLE.values()]
    )
    older_index = np.linspace(0.4, 1.8, len(names))
    expected_index = np.where(in_disabled_cell, 1.0, older_index)
    # Household mode has an index of 1 for everyone, so its costs are anchors.
    anchors = np.asarray(
        Simulation(situation=_disabled_cell_situation()).calculate(
            "medicaid_cost_if_enrolled", 2026
        )
    )

    stored = Simulation(
        situation=_disabled_cell_situation(
            {"medicaid_slcsp_relative_cost_index": dict(zip(names, older_index))}
        ),
        reform=NoPolicyChange,
    )
    stored.is_over_dataset = True
    stored.baseline.is_over_dataset = True
    for simulation in (stored.baseline, stored):
        np.testing.assert_allclose(
            simulation.calculate("medicaid_cost_if_enrolled", 2026),
            anchors * expected_index,
            rtol=1e-6,
        )

    supplied = Simulation(situation=_disabled_cell_situation(), reform=NoPolicyChange)
    supplied.is_over_dataset = True
    supplied.supply_current_law_values(
        CurrentLawValues(
            {
                (
                    "medicaid_slcsp_relative_cost_index",
                    PeriodKey.from_period("2026"),
                ): older_index
            },
            {key: entity.ids for key, entity in supplied.populations.items()},
        )
    )
    np.testing.assert_allclose(
        supplied.calculate("medicaid_slcsp_relative_cost_index", 2026),
        older_index,
        rtol=1e-6,
    )
    np.testing.assert_allclose(
        supplied.calculate("medicaid_cost_if_enrolled", 2026),
        anchors * expected_index,
        rtol=1e-6,
    )


def _new_jersey_adults(**columns):
    """New Jersey adults of 45, each alone and enrolled in Medicaid, with the
    given person columns."""
    ids = np.arange(1, len(next(iter(columns.values()))) + 1)
    person = pd.DataFrame(
        {"person_id": ids, "age": 45, "medicaid_enrolled": True, **columns}
    )
    tables = {"person": person}
    for entity in US_ENTITIES:
        if entity != "person":
            person[f"person_{entity}_id"] = ids
            tables[entity] = pd.DataFrame({f"{entity}_id": ids})
    tables["household"]["household_weight"] = 1_000.0
    tables["household"]["state_fips"] = 34
    return USSingleYearDataset(**tables, time_period=2026)


def _disability_benefit_dataset(column):
    """Four adults; the first two receive disability benefits, six months and 30
    months long, under ``column``."""
    return _new_jersey_adults(
        **{
            column: [18_000.0, 18_000.0, 0.0, 0.0],
            "months_receiving_social_security_disability": [6, 30, 0, 0],
            "is_disabled": [False, False, True, False],
        }
    )


@pytest.mark.parametrize(
    "column", ["social_security_disability", "social_security_disability_reported"]
)
def test_disability_benefit_reforms_leave_dataset_groups_and_prices_unchanged(column):
    """A dataset can carry the benefit under its public or its reported name.
    Either puts the recipient in DISABLED, and neither a cut nor an end to the
    benefit moves the group. The price stays too, except for the recipient whose
    Medicare rests on the benefit: ending it makes Medicaid the primary payer,
    as other Medicare reforms do."""

    def values(simulation, variable):
        return np.asarray(
            simulation.calculate(variable, 2026, use_weights=False, decode_enums=True)
            if variable == "medicaid_cost_group"
            else simulation.calculate(variable, 2026, use_weights=False)
        )

    def benefit_reform(changes):
        return Reform.from_dict(
            {
                f"gov.contrib.ssa.benefit_levers.{path}": {
                    "2020-01-01.2100-12-31": value
                }
                for path, value in changes.items()
            },
            country_id="us",
        )

    dataset = _disability_benefit_dataset(column)
    baseline = Microsimulation(dataset=dataset)
    groups = ["DISABLED", "DISABLED", "ADULT_OTHER", "ADULT_OTHER"]
    assert list(values(baseline, "medicaid_cost_group")) == groups
    prices = values(baseline, "medicaid_cost_if_enrolled")
    assert float(prices[0]) == pytest.approx(_disabled_anchor("NJ"), rel=1e-6)
    assert float(prices[2]) == pytest.approx(
        PER_ENROLLEE.new_adult.NJ("2026-01-01"), rel=1e-6
    )

    cut = Microsimulation(
        dataset=dataset,
        reform=benefit_reform(
            {"across_the_board.start_year": 2026, "across_the_board.rate": -0.25}
        ),
    )
    np.testing.assert_allclose(
        values(cut, "social_security_disability"), [13_500, 13_500, 0, 0]
    )
    assert list(values(cut, "medicaid_cost_group")) == groups
    np.testing.assert_array_equal(values(cut, "medicaid_cost_if_enrolled"), prices)

    ended = Microsimulation(
        dataset=dataset, reform=benefit_reform({"payable.share": 0})
    )
    np.testing.assert_array_equal(values(ended, "social_security_disability"), 0)
    assert list(values(ended, "medicaid_cost_group")) == groups
    ended_prices = values(ended, "medicaid_cost_if_enrolled")
    np.testing.assert_array_equal(ended_prices[[0, 2, 3]], prices[[0, 2, 3]])
    assert float(ended_prices[1]) == pytest.approx(_disabled_anchor("NJ"), rel=1e-6)


class NoDisabilityBenefits(Reform):
    """Ends the benefit in code, as a structural reform does."""

    def apply(self):
        class social_security_disability(Variable):
            value_type = float
            entity = Person
            definition_period = YEAR
            label = "Social Security disability benefits"
            unit = "currency-USD"

            def formula(person, period, parameters):
                return np.zeros(person.count)

        self.replace_variable(social_security_disability)


@pytest.mark.parametrize("route", ["constructor", "named_branch"])
def test_structural_benefit_reform_on_public_name_data_keeps_group_and_price(route):
    """Data that carry only social_security_disability, the benefit's public
    name, keep a recipient's group when a reform replaces that variable's
    formula, whether or not the reform gets its own branch. The price stays too,
    except for the recipient whose Medicare rests on the benefit."""
    dataset = _disability_benefit_dataset("social_security_disability")
    baseline = Microsimulation(dataset=dataset)
    if route == "constructor":
        reformed = Microsimulation(dataset=dataset, reform=NoDisabilityBenefits)
    else:
        reformed = baseline.get_branch("no_benefits", clone_system=True)
        reformed.apply_reform(NoDisabilityBenefits)

    def values(simulation, variable):
        return np.asarray(simulation.calculate(variable, 2026, use_weights=False))

    np.testing.assert_array_equal(values(reformed, "social_security_disability"), 0)
    assert list(values(reformed, "medicaid_cost_group"))[:2] == ["DISABLED"] * 2
    # The second recipient's Medicare rests on the benefit, so only the first
    # keeps the same payer.
    for person in (0, 2, 3):
        assert values(reformed, "medicaid_cost_if_enrolled")[person] == pytest.approx(
            values(baseline, "medicaid_cost_if_enrolled")[person], rel=1e-9
        )


class NoSSI(Reform):
    """Ends SSI in code, as a structural reform does."""

    def apply(self):
        class ssi(Variable):
            value_type = float
            entity = Person
            definition_period = MONTH
            label = "SSI"
            unit = "currency-USD"

            def formula(person, period, parameters):
                return np.zeros(person.count)

        self.replace_variable(ssi)


ABOLISH_SSI = Reform.from_dict(
    {"gov.ssa.ssi.abolish_ssi": {"2020-01-01.2100-12-31": True}}, country_id="us"
)


@pytest.mark.parametrize("reform", [ABOLISH_SSI, NoSSI])
@pytest.mark.parametrize("route", ["constructor", "named_branch"])
def test_only_a_supplied_ssi_amount_counts_and_ssi_reforms_keep_group_and_price(
    route, reform
):
    """An amount supplied for ssi puts a person under 65 in DISABLED. One the
    model calculates does not, even when it is calculated first. Neither
    ending SSI by parameter nor replacing its formula moves anyone."""
    traits = {
        "is_disabled": [True, True, False],
        # Set directly, so the second person gets calculated SSI while no trait
        # of the cost group holds.
        "is_ssi_disabled": [False, True, False],
    }
    dataset = _new_jersey_adults(**traits, ssi=[11_000.0, 0.0, 0.0])
    baseline = Microsimulation(dataset=dataset)
    if route == "constructor":
        reformed = Microsimulation(dataset=dataset, reform=reform)
    else:
        reformed = baseline.get_branch("no_ssi", clone_system=True)
        reformed.apply_reform(reform)

    def values(simulation, variable):
        return np.asarray(
            simulation.calculate(variable, 2026, use_weights=False, decode_enums=True)
            if variable == "medicaid_cost_group"
            else simulation.calculate(variable, 2026, use_weights=False)
        )

    calculated = Microsimulation(dataset=_new_jersey_adults(**traits))
    amounts = values(calculated, "ssi")
    assert amounts[1] > 0 and amounts[0] == amounts[2] == 0
    assert list(values(calculated, "medicaid_cost_group")) == ["ADULT_OTHER"] * 3

    groups = ["DISABLED", "ADULT_OTHER", "ADULT_OTHER"]
    prices = [_disabled_anchor("NJ")] + [PER_ENROLLEE.new_adult.NJ("2026-01-01")] * 2
    for simulation in (baseline, reformed):
        values(simulation, "ssi")
        assert list(values(simulation, "medicaid_cost_group")) == groups
        np.testing.assert_allclose(
            values(simulation, "medicaid_cost_if_enrolled"), prices, rtol=1e-6
        )


@pytest.mark.parametrize("reform", [ABOLISH_SSI, NoSSI])
@pytest.mark.parametrize("route", ["constructor", "named_branch"])
def test_ending_calculated_ssi_keeps_every_group_and_price(route, reform):
    """The first two people get SSI the model calculates, and no SSI is supplied.
    The first meets the SSI disability criteria, so is in DISABLED. The second
    has no trait of the group. Ending SSI takes both payments to zero and moves
    neither person."""
    dataset = _new_jersey_adults(
        meets_ssi_disability_criteria=[True, False, False],
        is_ssi_disabled=[True, True, False],
    )

    def values(simulation, variable):
        return np.asarray(
            simulation.calculate(variable, 2026, use_weights=False, decode_enums=True)
            if variable == "medicaid_cost_group"
            else simulation.calculate(variable, 2026, use_weights=False)
        )

    baseline = Microsimulation(dataset=dataset)
    payments = values(baseline, "ssi")
    assert (payments[:2] > 0).all() and payments[2] == 0
    if route == "constructor":
        reformed = Microsimulation(dataset=dataset, reform=reform)
    else:
        reformed = baseline.get_branch("no_ssi", clone_system=True)
        reformed.apply_reform(reform)
    np.testing.assert_array_equal(values(reformed, "ssi"), 0)

    prices = [_disabled_anchor("NJ")] + [PER_ENROLLEE.new_adult.NJ("2026-01-01")] * 2
    for simulation in (baseline, reformed):
        assert list(values(simulation, "medicaid_cost_group")) == [
            "DISABLED",
            "ADULT_OTHER",
            "ADULT_OTHER",
        ]
        np.testing.assert_allclose(
            values(simulation, "medicaid_cost_if_enrolled"), prices, rtol=1e-6
        )


class NeutralizedBenefits(Reform):
    def apply(self):
        self.neutralize_variable("ssi")
        self.neutralize_variable("social_security_disability")


@pytest.mark.parametrize(
    "route, groups",
    [
        ("named_branch", ["DISABLED", "DISABLED", "DISABLED", "ADULT_OTHER"]),
        # Core never stores an input for a variable the constructor's reform
        # neutralizes, so only the reported name survives.
        ("constructor", ["ADULT_OTHER", "DISABLED", "ADULT_OTHER", "ADULT_OTHER"]),
    ],
)
def test_neutralized_benefits_keep_groups_on_a_branch_and_drop_inputs_in_a_constructor(
    route, groups
):
    """The first person's benefit is under its public name, the second's under
    its reported name and the third's is an SSI amount."""
    dataset = _new_jersey_adults(
        social_security_disability=[18_000.0, 0.0, 0.0, 0.0],
        social_security_disability_reported=[0.0, 18_000.0, 0.0, 0.0],
        months_receiving_social_security_disability=[6, 6, 0, 0],
        ssi=[0.0, 0.0, 11_000.0, 0.0],
    )
    baseline = Microsimulation(dataset=dataset)
    if route == "constructor":
        reformed = Microsimulation(dataset=dataset, reform=NeutralizedBenefits)
    else:
        reformed = baseline.get_branch("no_benefits", clone_system=True)
        reformed.apply_reform(NeutralizedBenefits)

    def values(simulation, variable):
        return np.asarray(
            simulation.calculate(variable, 2026, use_weights=False, decode_enums=True)
            if variable == "medicaid_cost_group"
            else simulation.calculate(variable, 2026, use_weights=False)
        )

    assert list(values(baseline, "medicaid_cost_group")) == [
        "DISABLED",
        "DISABLED",
        "DISABLED",
        "ADULT_OTHER",
    ]
    for benefit in ("ssi", "social_security_disability"):
        np.testing.assert_array_equal(values(reformed, benefit), 0)
    assert list(values(reformed, "medicaid_cost_group")) == groups
    if route == "constructor":
        assert list(values(reformed.baseline, "medicaid_cost_group")) == groups
    other_adult = PER_ENROLLEE.new_adult.NJ("2026-01-01")
    np.testing.assert_allclose(
        values(reformed, "medicaid_cost_if_enrolled"),
        [
            _disabled_anchor("NJ") if group == "DISABLED" else other_adult
            for group in groups
        ],
        rtol=1e-6,
    )


@pytest.mark.parametrize("route", ["constructor", "named_branch"])
def test_buy_in_price_survives_expansion_reform(route):
    """Exercise both current-law lookup APIs with a cold baseline category."""
    situation = {
        "people": {
            "worker": {
                "age": {2026: 30},
                "employment_income": {2026: 26_000},
                "is_disabled": {2026: True},
            }
        },
        "households": {"home": {"members": ["worker"], "state_code": {2026: "CA"}}},
    }
    reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.categories.adult.income_limit.CA": {
                "2026-01-01.2026-12-31": 2.5
            }
        },
        country_id="us",
    )
    if route == "constructor":
        reformed = Simulation(situation=situation, reform=reform)
        baseline = reformed.current_law_simulation()
    else:
        baseline = Simulation(situation=situation)
        reformed = baseline.get_branch("expansion", clone_system=True)
        reformed.apply_reform(reform)

    for sim, category in [(reformed, "ADULT"), (baseline, "WORKING_DISABLED_BUY_IN")]:
        assert (
            str(sim.calculate("medicaid_category", 2026, decode_enums=True)[0])
            == category
        )
        assert (
            str(sim.calculate("medicaid_cost_group", 2026, decode_enums=True)[0])
            == "DISABLED"
        )
        # CA FY 2024 disabled x community share x CMS projection to 2026.
        price = 42_127.50 * 0.89 * (16_486 / 15_474) * (13_082 / 12_442)
        assert sim.calculate("medicaid_cost_if_enrolled", 2026)[0] == pytest.approx(
            price, abs=0.01
        )


def test_buy_in_alignment_keeps_matches_when_a_branch_adds_a_person():
    from types import SimpleNamespace

    from policyengine_us.variables.gov.hhs.medicaid.costs.medicaid_slcsp_relative_cost_index import (
        _align_baseline_values,
    )

    def population(ids):
        return SimpleNamespace(populations={"person": SimpleNamespace(ids=ids)})

    base = population([10, 20])
    branch = population([20, 5, 10, 30])
    eligible = np.array([False, True])
    np.testing.assert_array_equal(
        _align_baseline_values(base, branch, eligible, unmatched=False),
        [True, False, False, False],
    )
    # The relative index still needs a complete match.
    assert _align_baseline_values(base, branch, np.array([1.1, 0.9])) is None
