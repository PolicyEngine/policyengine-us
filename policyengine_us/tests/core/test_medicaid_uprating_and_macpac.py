"""CMS NHE Medicaid medical-cost uprating and MACPAC group tables.

Tests the Medicaid cost parameter foundation:
- CMS NHE Projections 2025-2034 Table 17 Row 25 (``medicaid_spending_per_enrollee``)
  and Table 1 Row 35 (``nhe_per_capita``), plus their 2035-2100 Medicare Trustees
  long-range health spending glide.
- Unwinding-bridged post-2024 uprating of ``calibration.gov.hhs.medicaid.totals``
  (``spending`` and ``enrollment``) in ``extend_medicaid_totals``, verifying that
  both single-household and dataset modes grow per-enrollee Medicaid costs at the
  same CMS NHE medical-cost path while preserving all authored 2020-2024 anchors
  and honoring reform overrides.
- MACPAC MACStats FY2022, FY2023 (Feb 2026 edition) and FY2024 (Dec 2026
  edition), Exhibits 14 & 21: eligibility-group spending, enrollment, and
  national per-capita tables across
  all 51 jurisdictions.

Why Python: verifies exhaustive CMS NHE transcription, multi-decade closed-form
glide arithmetic through 2100, raw-YAML anchor preservation across all 51 states,
dataset-mode weight-scaling consistency, atomic validation guards, and reform
isolation on minimal parameter trees without rebuilding the full tax-benefit
system.
"""

import math
from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.data.economic_assumptions import MICRODATA_UPRATING_OVERRIDES
from policyengine_us.parameters.uprating_extensions import (
    MEDICAID_UNWINDING_BRIDGE_YEARS,
    extend_medicaid_totals,
)
from policyengine_us.parameter_calculations.long_range import (
    HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
)
from policyengine_us.system import system

PARAMETERS = system.parameters
CMS = PARAMETERS.calibration.gov.hhs.cms
MEDICAID = PARAMETERS.calibration.gov.hhs.medicaid
POPULATION = PARAMETERS.calibration.gov.census.populations.total
PARAMETER_DIR = Path(__file__).parents[2] / "parameters"
MEDICAID_DIR = PARAMETER_DIR / "calibration/gov/hhs/medicaid"

FIRST_CMS_YEAR, LAST_CMS_YEAR, END_YEAR = 2013, 2034, 2100
CMS_YEARS = tuple(range(FIRST_CMS_YEAR, LAST_CMS_YEAR + 1))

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

# CMS NHE Projections 2025-2034
# (https://www.cms.gov/files/zip/nhe-projections-tables.zip,
# Last-Modified 2026-09-03, sha256 264f8226...cd70).
# Table 17 Row 25: Spending per Enrollee ($): Medicaid.
CMS_MEDICAID_SPENDING_PER_ENROLLEE = dict(
    zip(
        CMS_YEARS,
        (
            7_532,
            7_463,
            7_596,
            7_690,
            7_825,
            8_131,
            8_446,
            8_823,
            8_713,
            8_893,
            9_473,
            11_050,
            12_442,
            13_082,
            13_730,
            14_266,
            14_901,
            15_526,
            16_214,
            16_939,
            17_730,
            18_554,
        ),
    )
)

# Table 17 Row 6: Spending ($ billions): Medicaid.
CMS_MEDICAID_SPENDING_BILLIONS = dict(
    zip(
        CMS_YEARS,
        (
            445.0,
            498.2,
            543.0,
            564.9,
            578.8,
            596.8,
            615.4,
            672.5,
            738.1,
            809.9,
            873.7,
            931.7,
            1009.0,
            1057.1,
            1077.6,
            1115.7,
            1172.1,
            1226.4,
            1290.6,
            1359.0,
            1433.8,
            1518.6,
        ),
    )
)

# Table 17 Row 15: Enrollment (millions): Medicaid.
CMS_MEDICAID_ENROLLMENT_MILLIONS = dict(
    zip(
        CMS_YEARS,
        (
            59.1,
            66.8,
            71.5,
            73.5,
            74.0,
            73.4,
            72.9,
            76.2,
            84.7,
            91.1,
            92.2,
            84.3,
            81.1,
            80.8,
            78.5,
            78.2,
            78.7,
            79.0,
            79.6,
            80.2,
            80.9,
            81.8,
        ),
    )
)

# Table 1 Row 35: Per Capita Amount: National Health Expenditures ($).
CMS_NHE_PER_CAPITA = dict(
    zip(
        CMS_YEARS,
        (
            9_024,
            9_421,
            9_860,
            10_229,
            10_582,
            11_042,
            11_487,
            12_637,
            13_137,
            13_689,
            14_580,
            15_474,
            16_486,
            17_496,
            18_295,
            19_204,
            20_141,
            21_092,
            22_095,
            23_124,
            24_289,
            25_513,
        ),
    )
)

ELIGIBILITY_GROUPS = (
    "child",
    "expansion_adults",
    "non_expansion_adults",
    "disabled",
    "aged",
)


def _independent_glide_rate(year: int, short_rate: float) -> float:
    """Closed-form Trustees glide rate from 2034's short_rate to 4.3% (2050)
    and 4.1% (2100), without importing production interpolation helpers."""
    if year <= 2050:
        share = (year - LAST_CMS_YEAR) / (2050 - LAST_CMS_YEAR)
        return short_rate + (0.043 - short_rate) * share
    share = (year - 2050) / (END_YEAR - 2050)
    return 0.043 + (0.041 - 0.043) * share


def _independent_medicaid_pe(year: int) -> float:
    if year <= LAST_CMS_YEAR:
        return float(CMS_MEDICAID_SPENDING_PER_ENROLLEE[year])
    short_rate = (
        CMS_MEDICAID_SPENDING_PER_ENROLLEE[2034]
        / CMS_MEDICAID_SPENDING_PER_ENROLLEE[2033]
        - 1
    )
    capped = min(year, END_YEAR)
    return CMS_MEDICAID_SPENDING_PER_ENROLLEE[LAST_CMS_YEAR] * math.prod(
        1 + _independent_glide_rate(y, short_rate)
        for y in range(LAST_CMS_YEAR + 1, capped + 1)
    )


def _independent_bridged_factor(year: int) -> float:
    """Cumulative per-enrollee growth factor from 2024 to ``year``."""
    if year == 2024:
        return 1.0
    factor = CMS_NHE_PER_CAPITA[2025] / CMS_NHE_PER_CAPITA[2024]
    if year == 2025:
        return factor
    return factor * (_independent_medicaid_pe(year) / _independent_medicaid_pe(2025))


# --- 1. CMS NHE transcription & long-range glide ---


@pytest.mark.parametrize("year", CMS_YEARS)
def test_cms_medicaid_spending_per_enrollee_transcription(year):
    assert (
        CMS.medicaid_spending_per_enrollee(f"{year}-01-01")
        == (CMS_MEDICAID_SPENDING_PER_ENROLLEE[year])
    )


@pytest.mark.parametrize("year", CMS_YEARS)
def test_cms_medicaid_per_enrollee_matches_spending_over_enrollment(year):
    spending = CMS_MEDICAID_SPENDING_BILLIONS[year]
    enrollment = CMS_MEDICAID_ENROLLMENT_MILLIONS[year]
    low = 1_000 * (spending - 0.05) / (enrollment + 0.05) - 0.5
    high = 1_000 * (spending + 0.05) / (enrollment - 0.05) + 0.5
    assert low <= CMS_MEDICAID_SPENDING_PER_ENROLLEE[year] <= high


@pytest.mark.parametrize("year", CMS_YEARS)
def test_cms_nhe_per_capita_transcription(year):
    assert CMS.nhe_per_capita(f"{year}-01-01") == CMS_NHE_PER_CAPITA[year]


@pytest.mark.parametrize("year", range(LAST_CMS_YEAR + 1, END_YEAR + 1))
def test_cms_medicaid_spending_per_enrollee_glides_to_trustees_rates(year):
    actual = CMS.medicaid_spending_per_enrollee(f"{year}-01-01")
    expected = _independent_medicaid_pe(year)
    assert actual == pytest.approx(expected, rel=1e-9)


def test_cms_series_hold_2100_value_afterwards():
    for series in (CMS.medicaid_spending_per_enrollee, CMS.nhe_per_capita):
        val_2100 = series("2100-01-01")
        assert val_2100 > series("2034-01-01")
        assert series("2101-01-01") == val_2100
        assert series("2150-01-01") == val_2100


# --- 2. MACPAC FY2022-FY2024 eligibility-group parameter integrity ---


@pytest.mark.parametrize("group", ELIGIBILITY_GROUPS)
def test_macpac_group_tables_have_all_51_jurisdictions_and_matched_dates(group):
    spend_raw = yaml.safe_load(
        (MEDICAID_DIR / f"spending/by_eligibility_group/{group}.yaml").read_text()
    )
    enroll_raw = yaml.safe_load((MEDICAID_DIR / f"enrollment/{group}.yaml").read_text())

    spend_states = {k for k in spend_raw if k not in ("description", "metadata")}
    enroll_states = {k for k in enroll_raw if k not in ("description", "metadata")}

    assert spend_states == ALL_51_JURISDICTIONS
    assert enroll_states == ALL_51_JURISDICTIONS

    expected_dates = {"2022-01-01", "2023-01-01", "2024-01-01"}
    for state in ALL_51_JURISDICTIONS:
        sp_dates = {str(d) for d in spend_raw[state]}
        en_dates = {str(d) for d in enroll_raw[state]}
        assert sp_dates == expected_dates, (group, state, sp_dates)
        assert en_dates == expected_dates, (group, state, en_dates)

        for d_key in spend_raw[state]:
            sp_val = spend_raw[state][d_key]
            en_val = enroll_raw[state][d_key]
            assert (sp_val == 0) == (en_val == 0), (group, state, d_key, sp_val, en_val)
            if en_val > 0:
                per_enrollee = sp_val / en_val
                # Arkansas's non-expansion adult group consists mostly of
                # limited-benefit enrollees ($9M / 13k = $692 in FY2022).
                assert 500 <= per_enrollee <= 80_000, (
                    group,
                    state,
                    d_key,
                    per_enrollee,
                )


def test_macpac_key_values_and_nevada_vermont_fixes():
    # Nevada previously missing from non_expansion_adults.yaml
    non_exp_sp = MEDICAID.spending.by_eligibility_group.non_expansion_adults
    assert non_exp_sp.NV("2022-01-01") == 404_000_000
    assert non_exp_sp.NV("2023-01-01") == 452_000_000

    # Expansion adults properly separates FY2022 and FY2023 (SD expanded July 2023)
    exp_sp = MEDICAID.spending.by_eligibility_group.expansion_adults
    exp_en = MEDICAID.enrollment.expansion_adults
    assert exp_sp.OR("2022-01-01") == 5_584_000_000
    assert exp_sp.OR("2023-01-01") == 6_248_000_000
    assert exp_en.OR("2023-01-01") == 818_000
    assert exp_sp.SD("2022-01-01") == 0
    assert exp_sp.SD("2023-01-01") == 59_000_000
    assert exp_en.SD("2023-01-01") == 12_000

    # Non-expansion TX stays zero in both spending and enrollment
    assert exp_sp.TX("2023-01-01") == 0
    assert exp_en.TX("2023-01-01") == 0

    # Vermont FY2023 group breakdown sums to Exhibit 21 total ($1,894.31M)
    vt_total_2023 = sum(
        getattr(MEDICAID.spending.by_eligibility_group, g).VT("2023-01-01")
        for g in ELIGIBILITY_GROUPS
    )
    assert vt_total_2023 == 1_894_300_000

    # National fallback per_capita table has matched FY2022 and FY2023 entries
    pc = MEDICAID.totals.per_capita
    assert pc.CHILD("2022-01-01") == 3_538
    assert pc.CHILD("2023-01-01") == 3_702
    assert pc.EXPANSION_ADULT("2023-01-01") == 7_379
    assert pc.NON_EXPANSION_ADULT("2023-01-01") == 5_168
    assert pc.AGED_DISABLED("2023-01-01") == 22_518
    assert pc.NONE("2023-01-01") == 0


def test_macpac_fy2024_key_values():
    exp_sp = MEDICAID.spending.by_eligibility_group.expansion_adults
    exp_en = MEDICAID.enrollment.expansion_adults
    # MACStats Dec 2026: Oregon $16,053.1M x 41.51% (printed as 41.5%) and 857k enrollees.
    assert exp_sp.OR("2024-01-01") == 6_664_000_000
    assert exp_en.OR("2024-01-01") == 857_000
    # North Carolina expanded on December 1, 2023.
    assert exp_sp.NC("2023-01-01") == 0
    assert exp_sp.NC("2024-01-01") == 4_331_000_000
    assert exp_en.NC("2024-01-01") == 600_000
    # Texas had not expanded; MACPAC's 43 people and $1.5M are left out.
    assert exp_sp.TX("2024-01-01") == 0
    assert exp_en.TX("2024-01-01") == 0

    # Vermont group breakdown sums to the Exhibit 21 total ($2,015.07M).
    vt_total_2024 = sum(
        getattr(MEDICAID.spending.by_eligibility_group, g).VT("2024-01-01")
        for g in ELIGIBILITY_GROUPS
    )
    assert vt_total_2024 == 2_015_070_000

    # Sums over states of Exhibit 14 (thousands of people) and of Exhibit 21's
    # total times each group's share ($ millions), each cell rounded as stored.
    # Vermont's withheld groups are left out of spending.
    for group, (thousands, millions) in {
        "child": (35_532, 134_532),
        "expansion_adults": (27_405, 186_520),
        "non_expansion_adults": (19_057, 97_419),
        "disabled": (9_461, 264_711),
        "aged": (10_349, 203_417),
    }.items():
        people = MEDICAID.enrollment.children[group].children
        dollars = MEDICAID.spending.by_eligibility_group.children[group].children
        assert (
            sum(people[st]("2024-01-01") for st in ALL_51_JURISDICTIONS)
            == thousands * 1_000
        ), group
        assert (
            sum(dollars[st]("2024-01-01") for st in ALL_51_JURISDICTIONS - {"VT"})
            == millions * 1_000_000
        ), group

    pc = MEDICAID.totals.per_capita
    assert pc.CHILD("2024-01-01") == 3_952
    assert pc.EXPANSION_ADULT("2024-01-01") == 7_017
    assert pc.NON_EXPANSION_ADULT("2024-01-01") == 5_281
    assert pc.AGED_DISABLED("2024-01-01") == 24_203
    assert pc.NONE("2024-01-01") == 0


# --- 3. Post-2024 Medicaid state totals extension ---


def test_authored_2020_to_2024_totals_preserved_bit_for_bit():
    raw_spending = yaml.safe_load((MEDICAID_DIR / "totals/spending.yaml").read_text())
    raw_enrollment = yaml.safe_load(
        (MEDICAID_DIR / "totals/enrollment.yaml").read_text()
    )

    for state in ALL_51_JURISDICTIONS:
        sp_param = getattr(MEDICAID.totals.spending, state)
        en_param = getattr(MEDICAID.totals.enrollment, state)
        for year in range(2020, 2025):
            date_str = f"{year}-01-01"
            raw_sp = next(
                v for k, v in raw_spending[state].items() if str(k) == date_str
            )
            raw_en = next(
                v for k, v in raw_enrollment[state].items() if str(k) == date_str
            )
            assert sp_param(date_str) == raw_sp
            assert en_param(date_str) == raw_en


@pytest.mark.parametrize("year", [2025, 2026, 2027, 2030, 2034, 2035, 2050, 2075, 2100])
def test_projected_totals_match_bridged_nhe_and_population_growth(year):
    pop_ratio = POPULATION(f"{year}-01-01") / POPULATION("2024-01-01")
    pe_ratio = _independent_bridged_factor(year)

    for state in ("CA", "NJ", "TX", "WY"):
        sp = getattr(MEDICAID.totals.spending, state)
        en = getattr(MEDICAID.totals.enrollment, state)

        assert en(f"{year}-01-01") == pytest.approx(
            en("2024-01-01") * pop_ratio, rel=1e-12
        )
        assert sp(f"{year}-01-01") == pytest.approx(
            sp("2024-01-01") * pe_ratio * pop_ratio, rel=1e-9
        )
        assert (sp(f"{year}-01-01") / en(f"{year}-01-01")) == pytest.approx(
            (sp("2024-01-01") / en("2024-01-01")) * pe_ratio, rel=1e-9
        )


def test_2025_bridges_unwinding_without_double_counting_composition_jump():
    nj_2024 = MEDICAID.totals.spending.NJ("2024-01-01") / MEDICAID.totals.enrollment.NJ(
        "2024-01-01"
    )
    nj_2025 = MEDICAID.totals.spending.NJ("2025-01-01") / MEDICAID.totals.enrollment.NJ(
        "2025-01-01"
    )
    growth_2025 = nj_2025 / nj_2024 - 1
    assert growth_2025 == pytest.approx(16_486 / 15_474 - 1, rel=1e-12)
    # Must be well below Table 17's +12.6% unwinding jump.
    assert growth_2025 < 0.07


def test_projected_totals_hold_2100_value_afterwards():
    for state in ("NJ", "TX"):
        sp = getattr(MEDICAID.totals.spending, state)
        en = getattr(MEDICAID.totals.enrollment, state)
        assert sp("2101-01-01") == sp("2100-01-01")
        assert sp("2150-01-01") == sp("2100-01-01")
        assert en("2101-01-01") == en("2100-01-01")
        assert en("2150-01-01") == en("2100-01-01")


# --- 4. Single-household & dataset-mode simulation consistency ---


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2034, 2050, 2100])
def test_single_household_medicaid_cost_grows_at_bridged_nhe_rate(year):
    sim = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {year: 40},
                    "is_medicaid_eligible": {year: True},
                    "takes_up_medicaid_if_eligible": {year: True},
                }
            },
            "households": {
                "household": {"members": ["adult"], "state_code": {year: "NJ"}}
            },
        }
    )
    cost = float(sim.calculate("medicaid_cost_if_enrolled", year)[0])
    # Lone 40-year-old childless NJ adult (ADULT_OTHER) is anchored to MACPAC
    # FY 2024 Exhibit 22 NJ New Adult Full-Benefit, grown from 2024 by the same
    # bridged CMS NHE path as the state totals.
    nj_adult_2024 = 7_881.36
    expected = nj_adult_2024 * _independent_bridged_factor(year)
    assert cost == pytest.approx(expected, rel=1e-6)


def test_dataset_mode_medicaid_cost_matches_single_household_growth_when_composition_fixed():
    # Confirm person_weight / household_weight both age with populations.total.
    assert (
        MICRODATA_UPRATING_OVERRIDES["person_weight"]
        == "calibration.gov.census.populations.total"
    )
    assert (
        system.variables["household_weight"].uprating
        == "calibration.gov.census.populations.total"
    )

    # Supply household_weight in 2024 only so the engine itself uprates
    # household_weight -> person_weight across 2024-2034 via populations.total.
    base_weights = [1_000.0, 2_000.0, 1_500.0]
    indices = [100.0, 200.0, 300.0]
    sim = Simulation(
        situation={
            "people": {
                f"p{i}": {
                    "age": {year: 40 for year in (2024, 2025, 2026, 2034)},
                    "medicaid_slcsp_cost_index": {
                        year: idx for year in (2024, 2025, 2026, 2034)
                    },
                    "medicaid_enrolled": {
                        year: True for year in (2024, 2025, 2026, 2034)
                    },
                }
                for i, idx in enumerate(indices)
            },
            "tax_units": {f"tu{i}": {"members": [f"p{i}"]} for i in range(3)},
            "spm_units": {f"su{i}": {"members": [f"p{i}"]} for i in range(3)},
            "families": {f"f{i}": {"members": [f"p{i}"]} for i in range(3)},
            "households": {
                f"h{i}": {
                    "members": [f"p{i}"],
                    "state_code": {year: "TX" for year in (2024, 2025, 2026, 2034)},
                    "household_weight": {2024: w},
                }
                for i, w in enumerate(base_weights)
            },
        }
    )
    sim.is_over_dataset = True

    per_enrollee_by_year = {}
    for year in (2024, 2025, 2026, 2034):
        weights = sim.calculate("person_weight", year)
        expected_pop_scale = POPULATION(f"{year}-01-01") / POPULATION("2024-01-01")
        np.testing.assert_allclose(
            weights, np.array(base_weights) * expected_pop_scale, rtol=1e-5
        )
        costs = sim.calculate("medicaid_cost_if_enrolled", year)
        p_pe = MEDICAID.per_enrollee
        expected_tx_adult = p_pe.national.new_adult(f"{year}-01-01") * (
            p_pe.total.TX(f"{year}-01-01") / p_pe.national.total(f"{year}-01-01")
        )
        assert np.sum(weights * costs) / np.sum(weights) == pytest.approx(
            expected_tx_adult, rel=1e-5
        )
        per_enrollee_by_year[year] = costs

    for year in (2025, 2026, 2034):
        expected_ratio = _independent_bridged_factor(year)
        np.testing.assert_allclose(
            per_enrollee_by_year[year] / per_enrollee_by_year[2024],
            np.full(3, expected_ratio),
            rtol=1e-5,
        )


def test_dataset_mode_preserves_per_enrollee_growth_when_enrollment_changes():
    # Under per-enrollee group anchors, when one of two identical enrollees
    # exits in 2025, the departing enrollee's cost drops to zero while the
    # remaining enrollee stays at 1.0 x the bridged medical-cost growth factor
    # (never doubling to conserve an exogenous state spending total).
    sim = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {2024: 40, 2025: 40},
                    "medicaid_slcsp_cost_index": {2024: 100.0, 2025: 100.0},
                    "medicaid_enrolled": {2024: True, 2025: True},
                },
                "p1": {
                    "age": {2024: 40, 2025: 40},
                    "medicaid_slcsp_cost_index": {2024: 100.0, 2025: 100.0},
                    "medicaid_enrolled": {2024: True, 2025: False},
                },
            },
            "tax_units": {"tu0": {"members": ["p0"]}, "tu1": {"members": ["p1"]}},
            "spm_units": {"su0": {"members": ["p0"]}, "su1": {"members": ["p1"]}},
            "families": {"f0": {"members": ["p0"]}, "f1": {"members": ["p1"]}},
            "households": {
                "h0": {
                    "members": ["p0"],
                    "state_code": {2024: "TX", 2025: "TX"},
                    "household_weight": {2024: 1_000.0},
                },
                "h1": {
                    "members": ["p1"],
                    "state_code": {2024: "TX", 2025: "TX"},
                    "household_weight": {2024: 1_000.0},
                },
            },
        }
    )
    sim.is_over_dataset = True

    cost_2024 = sim.calculate("medicaid_cost", 2024)
    cost_2025 = sim.calculate("medicaid_cost", 2025)

    assert float(cost_2025[1]) == 0.0
    assert float(cost_2025[0]) / float(cost_2024[0]) == pytest.approx(
        _independent_bridged_factor(2025), rel=1e-5
    )


# --- 5. Reform-override isolation & atomic validation guards ---


def test_reform_override_of_per_enrollee_anchor_isolated_from_baseline():
    baseline_nj_2026 = MEDICAID.per_enrollee.new_adult.NJ("2026-01-01")
    custom_per_enrollee = 11_500.0

    reform = Reform.from_dict(
        {
            "calibration.gov.hhs.medicaid.per_enrollee.new_adult.NJ": {
                "2026-01-01.2026-12-31": custom_per_enrollee
            }
        },
        country_id="us",
    )
    sim = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {2026: 40},
                    "is_medicaid_eligible": {2026: True},
                    "takes_up_medicaid_if_eligible": {2026: True},
                }
            },
            "households": {
                "household": {"members": ["adult"], "state_code": {2026: "NJ"}}
            },
        },
        reform=reform,
    )
    assert sim.calculate("medicaid_cost_if_enrolled", 2026)[0] == pytest.approx(
        custom_per_enrollee, rel=1e-6
    )
    assert MEDICAID.per_enrollee.new_adult.NJ("2026-01-01") == baseline_nj_2026


def _minimal_medicaid_tree(
    spending_nj=None,
    enrollment_nj=None,
    medicaid_pe=None,
    nhe_pc=None,
    population=None,
):
    return ParameterNode(
        "",
        data={
            "calibration": {
                "gov": {
                    "census": {
                        "populations": {
                            "total": {
                                "values": population
                                or {
                                    "2024-01-01": 100.0,
                                    "2025-01-01": 101.0,
                                    "2026-01-01": 102.0,
                                    "2027-01-01": 103.0,
                                }
                            }
                        }
                    },
                    "hhs": {
                        "cms": {
                            "medicaid_spending_per_enrollee": {
                                "values": medicaid_pe
                                or {
                                    "2024-01-01": 10_000.0,
                                    "2025-01-01": 12_000.0,
                                    "2026-01-01": 12_600.0,
                                    "2027-01-01": 13_230.0,
                                }
                            },
                            "nhe_per_capita": {
                                "values": nhe_pc
                                or {
                                    "2024-01-01": 15_000.0,
                                    "2025-01-01": 15_900.0,
                                    "2026-01-01": 16_854.0,
                                    "2027-01-01": 17_697.0,
                                }
                            },
                        },
                        "medicaid": {
                            "totals": {
                                "spending": {
                                    "NJ": {
                                        "values": spending_nj or {"2024-01-01": 1_000.0}
                                    }
                                },
                                "enrollment": {
                                    "NJ": {
                                        "values": enrollment_nj or {"2024-01-01": 100.0}
                                    }
                                },
                            }
                        },
                    },
                }
            }
        },
    )


def test_extend_medicaid_totals_preserves_future_entry_and_re_extension():
    # Pre-existing 2026-01-01 override is preserved, 2025 gets the bridge, and 2027 re-anchors.
    tree = _minimal_medicaid_tree(
        spending_nj={"2024-01-01": 1_000.0, "2026-01-01": 2_000.0}
    )
    extend_medicaid_totals(tree, end_year=2027)
    sp = tree.calibration.gov.hhs.medicaid.totals.spending.NJ
    assert sp("2024-01-01") == 1_000.0
    assert sp("2025-01-01") == pytest.approx(
        1_000.0 * (15_900.0 / 15_000.0) * (101.0 / 100.0), rel=1e-12
    )
    assert sp("2026-01-01") == 2_000.0
    assert sp("2027-01-01") == pytest.approx(
        2_000.0 * (13_230.0 / 12_600.0) * (103.0 / 102.0), rel=1e-12
    )

    # Pre-existing mid-year override (2026-07-01) preserves uncovered Januarys (2025, 2026-01-01),
    # keeps 2026-07-01 intact, and projects 2027 from the mid-year override.
    mid_tree = _minimal_medicaid_tree(
        spending_nj={"2024-01-01": 1_000.0, "2026-07-01": 2_000.0}
    )
    extend_medicaid_totals(mid_tree, end_year=2027)
    sp_mid = mid_tree.calibration.gov.hhs.medicaid.totals.spending.NJ
    expected_2025 = 1_000.0 * (15_900.0 / 15_000.0) * (101.0 / 100.0)
    expected_2026_h1 = (
        1_000.0 * (15_900.0 / 15_000.0) * (12_600.0 / 12_000.0) * (102.0 / 100.0)
    )
    assert sp_mid("2025-01-01") == pytest.approx(expected_2025, rel=1e-12)
    assert sp_mid("2026-01-01") == pytest.approx(expected_2026_h1, rel=1e-12)
    assert sp_mid("2026-06-30") == pytest.approx(expected_2026_h1, rel=1e-12)
    assert sp_mid("2026-07-01") == 2_000.0
    assert sp_mid("2026-12-31") == 2_000.0
    assert sp_mid("2027-01-01") == pytest.approx(
        2_000.0 * (13_230.0 / 12_600.0) * (103.0 / 102.0), rel=1e-12
    )

    # Sequential extension with a distant future override (2028) must not insert
    # a 2027 rollback that corrupts a later extension through 2027.
    t_staged = _minimal_medicaid_tree(
        spending_nj={"2024-01-01": 1_000.0, "2028-01-01": 2_000.0}
    )
    extend_medicaid_totals(t_staged, end_year=2026)
    extend_medicaid_totals(t_staged, end_year=2027)
    t_direct = _minimal_medicaid_tree(
        spending_nj={"2024-01-01": 1_000.0, "2028-01-01": 2_000.0}
    )
    extend_medicaid_totals(t_direct, end_year=2027)
    assert t_staged.calibration.gov.hhs.medicaid.totals.spending.NJ(
        "2027-01-01"
    ) == pytest.approx(
        t_direct.calibration.gov.hhs.medicaid.totals.spending.NJ("2027-01-01"),
        rel=1e-12,
    )
    assert t_staged.calibration.gov.hhs.medicaid.totals.spending.NJ("2028-01-01") == (
        2_000.0
    )

    # Filling a gap (2025) preserves an existing 2026-01-01 entry and its metadata.
    t_meta = _minimal_medicaid_tree(
        spending_nj={
            "2024-01-01": 1_000.0,
            "2026-01-01": {"value": 2_000.0, "metadata": {"reference": "custom-ref"}},
        }
    )
    extend_medicaid_totals(t_meta, end_year=2026)
    entry_2026 = next(
        v
        for v in t_meta.calibration.gov.hhs.medicaid.totals.spending.NJ.values_list
        if v.instant_str == "2026-01-01"
    )
    assert entry_2026.value == 2_000.0
    assert entry_2026.metadata.get("reference") == "custom-ref"

    # Sequential extension (2026 then 2027) matches single-pass extension to 2027.
    t1 = _minimal_medicaid_tree()
    extend_medicaid_totals(t1, end_year=2026)
    extend_medicaid_totals(t1, end_year=2027)
    t2 = _minimal_medicaid_tree()
    extend_medicaid_totals(t2, end_year=2027)
    assert t1.calibration.gov.hhs.medicaid.totals.spending.NJ(
        "2027-01-01"
    ) == pytest.approx(
        t2.calibration.gov.hhs.medicaid.totals.spending.NJ("2027-01-01"), rel=1e-12
    )


def test_extend_medicaid_totals_handles_single_active_leaf_both_directions():
    # Only spending needs extension (enrollment already populated through 2027).
    t_spend_only = _minimal_medicaid_tree(
        enrollment_nj={
            "2024-01-01": 100.0,
            "2025-01-01": 101.0,
            "2026-01-01": 102.0,
            "2027-01-01": 103.0,
        }
    )
    extend_medicaid_totals(t_spend_only, end_year=2027)
    assert t_spend_only.calibration.gov.hhs.medicaid.totals.spending.NJ(
        "2027-01-01"
    ) == pytest.approx(
        1_000.0 * (15_900.0 / 15_000.0) * (13_230.0 / 12_000.0) * (103.0 / 100.0),
        rel=1e-12,
    )

    # Only enrollment needs extension (spending already populated through 2027).
    t_enroll_only = _minimal_medicaid_tree(
        spending_nj={
            "2024-01-01": 1_000.0,
            "2025-01-01": 1_100.0,
            "2026-01-01": 1_200.0,
            "2027-01-01": 1_300.0,
        }
    )
    extend_medicaid_totals(t_enroll_only, end_year=2027)
    assert t_enroll_only.calibration.gov.hhs.medicaid.totals.enrollment.NJ(
        "2027-01-01"
    ) == pytest.approx(100.0 * (103.0 / 100.0), rel=1e-12)


def test_extend_medicaid_totals_validates_atomically():
    # Missing 2027 in medicaid_spending_per_enrollee must raise without mutating enrollment.
    tree = _minimal_medicaid_tree(
        medicaid_pe={"2024-01-01": 10_000.0, "2025-01-01": 12_000.0}
    )
    with pytest.raises(ValueError, match="medicaid_spending_per_enrollee"):
        extend_medicaid_totals(tree, end_year=2027)
    assert len(tree.calibration.gov.hhs.medicaid.totals.enrollment.NJ.values_list) == 1
    assert len(tree.calibration.gov.hhs.medicaid.totals.spending.NJ.values_list) == 1

    # Positive spending paired with zero enrollment must raise without mutating either series.
    zero_en_tree = _minimal_medicaid_tree(enrollment_nj={"2024-01-01": 0.0})
    with pytest.raises(ValueError, match="zero enrollment"):
        extend_medicaid_totals(zero_en_tree, end_year=2027)
    assert (
        len(zero_en_tree.calibration.gov.hhs.medicaid.totals.enrollment.NJ.values_list)
        == 1
    )
    assert (
        len(zero_en_tree.calibration.gov.hhs.medicaid.totals.spending.NJ.values_list)
        == 1
    )

    # Temporary mid-year zero enrollment (e.g. Jul-Sep = 0, Oct = 100) must be rejected.
    mid_zero_tree = _minimal_medicaid_tree(
        enrollment_nj={
            "2024-01-01": 100.0,
            "2025-01-01": 100.0,
            "2025-07-01": 0.0,
            "2025-10-01": 100.0,
        }
    )
    with pytest.raises(ValueError, match="zero enrollment"):
        extend_medicaid_totals(mid_zero_tree, end_year=2025)
    assert (
        len(mid_zero_tree.calibration.gov.hhs.medicaid.totals.spending.NJ.values_list)
        == 1
    )

    # Overflow during compounding must raise atomically before mutating enrollment or spending.
    overflow_tree = _minimal_medicaid_tree(
        spending_nj={"2024-01-01": 1e308},
        nhe_pc={
            "2024-01-01": 1.0,
            "2025-01-01": 10.0,
            "2026-01-01": 100.0,
            "2027-01-01": 1_000.0,
        },
    )
    with pytest.raises(ValueError, match="finite"):
        extend_medicaid_totals(overflow_tree, end_year=2027)
    assert (
        len(overflow_tree.calibration.gov.hhs.medicaid.totals.enrollment.NJ.values_list)
        == 1
    )
    assert (
        len(overflow_tree.calibration.gov.hhs.medicaid.totals.spending.NJ.values_list)
        == 1
    )

    # Bridge years constant is immutable and covers 2024 and 2025.
    assert MEDICAID_UNWINDING_BRIDGE_YEARS == frozenset({2024, 2025})
    assert dict(HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH) == {
        2050: 0.043,
        2100: 0.041,
    }
