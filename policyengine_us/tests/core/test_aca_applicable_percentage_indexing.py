"""Post-2027 ACA applicable percentage indexing.

Under 26 U.S.C. 36B(b)(3)(A)(ii), Rev. Proc. 2014-37 sections 3-4, 90 FR 27074
(June 25, 2025, final adoption at 90 FR 27169), and Rev. Proc. 2026-26
section 2, the ACA applicable percentage table is indexed each year by the
multiplicative quotient of private health insurance spending per enrollee
(excluding Medigap) growth over per-capita GDP growth in the preceding calendar
year, rounded to the nearest 0.01 percentage point (0.0001), half-up.

Why Python: verifies transcription of CMS NHE Projections 2025-2034 Table 17
and Table 1 calibration series, checks every projected year from 2028 through
2100 against an independent exact-rational reference implementation (without
importing production interpolation or rounding helpers), tests exact half-up
tie-breaking on repeating denominators, precedence, omitted-year and
atomicity validation guards on minimal parameter trees, and verifies
bounded/open-ended reform overrides and contrib-reform isolation without
rebuilding the full tax-benefit system. Household-level rate checks for 2028,
2035, and 2036 live in
``tests/policy/baseline/gov/aca/ptc/aca_required_contribution_percentage.yaml``.

Invariants:

1. CMS NHE transcription: every 2013-2034 value in
   ``phi_excluding_medigap_per_enrollee`` and ``gdp_per_capita`` matches CMS
   NHE Projections 2025-2034 Table 17 Row 61 and Table 1 Row 38.
2. Published IRS anchors: every authored 2014-2027 table in ``initial.yaml``
   and ``final.yaml`` is preserved bit-for-bit.
3. NHE projection window (2028-2035): every bracket matches the hand-derived
   CMS NHE Table 17 / Table 1 ratio spliced cumulatively onto 2027 Rev. Proc.
   2026-26 values and rounded half-up to 0.0001.
4. Long-range glide (2036-2100) and hold (2101+): the annual excess
   health-over-GDP ratio growth rate glides linearly from 2033-2034 to the
   2026 Medicare Trustees' multiplicative excess growth knots
   (``1.043 / 1.036 - 1`` in calendar year 2050, ``1.041 / 1.037 - 1`` in
   calendar year 2100), applied to the unrounded cumulative ratio before
   half-up rounding, stays monotonic and continuous at interior tier edges,
   and holds the 2100 table after 2100.
5. Tie-breaking, precedence, and guards: exact 0.00005 midpoints round up even
   with repeating intermediate denominators (e.g. GDP = 39), a newly published
   IRS year takes precedence and re-anchors later years, missing interior CMS
   observations and invalid target arrays raise ValueError before mutating
   either target, and module knots are immutable.
6. Reform and contrib isolation: parametric reforms overriding 2027-2099
   (bounded, restoring baseline in 2100, or open-ended, persisting past 2100)
   or 2029-2099 cleanly override the extended baseline without mutating the
   baseline tree or contrib ACA bracket tables.
"""

import datetime
import gc
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.parameters.uprating_extensions import (
    ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH,
    extend_aca_required_contribution_percentage,
)
from policyengine_us.system import system

PARAMETERS = system.parameters
RCP = PARAMETERS.gov.aca.required_contribution_percentage
CMS = PARAMETERS.calibration.gov.hhs.cms
PARAMETER_DIR = Path(__file__).parents[2] / "parameters"

FIRST_CMS_YEAR, LAST_CMS_YEAR, END_YEAR = 2013, 2034, 2100
CMS_YEARS = tuple(range(FIRST_CMS_YEAR, LAST_CMS_YEAR + 1))

# CMS NHE Projections 2025-2034 (https://www.cms.gov/files/zip/nhe-projections-tables.zip,
# Last-Modified 2026-09-03, sha256 264f8226...cd70).
# Table 17, Row 61: Private Health Insurance spending per enrollee ($) (excluding Medigap).
CMS_PHI_EXCLUDING_MEDIGAP = dict(
    zip(
        CMS_YEARS,
        (
            4_720,
            4_881,
            5_043,
            5_297,
            5_514,
            5_888,
            6_040,
            6_131,
            6_518,
            6_912,
            7_581,
            7_964,
            8_503,
            9_222,
            9_659,
            10_135,
            10_578,
            11_051,
            11_491,
            12_009,
            12_584,
            13_155,
        ),
    )
)

# Table 1, Row 38: Per Capita Gross Domestic Product ($).
CMS_GDP_PER_CAPITA = dict(
    zip(
        CMS_YEARS,
        (
            53_279,
            55_105,
            56_775,
            57_867,
            59_907,
            62_703,
            65_024,
            64_246,
            71_208,
            77_761,
            82_330,
            85_888,
            89_588,
            93_752,
            97_171,
            100_528,
            104_054,
            107_757,
            111_652,
            115_663,
            119_816,
            124_127,
        ),
    )
)

# Hand-derived 2028-2035 tables spliced from 2027 Rev. Proc. 2026-26 values:
# initial: [0.0215, 0.0323, 0.0430, 0.0678, 0.0866, 0.1022]
# final:   [0.0215, 0.0430, 0.0678, 0.0866, 0.1022, 0.1022]
EXPECTED_NHE_TABLES = {
    2028: (
        [0.0217, 0.0326, 0.0435, 0.0685, 0.0875, 0.1033],
        [0.0217, 0.0435, 0.0685, 0.0875, 0.1033, 0.1033],
    ),
    2029: (
        [0.0220, 0.0331, 0.0441, 0.0695, 0.0888, 0.1047],
        [0.0220, 0.0441, 0.0695, 0.0888, 0.1047, 0.1047],
    ),
    2030: (
        [0.0222, 0.0334, 0.0444, 0.0701, 0.0895, 0.1056],
        [0.0222, 0.0444, 0.0701, 0.0895, 0.1056, 0.1056],
    ),
    2031: (
        [0.0224, 0.0337, 0.0448, 0.0707, 0.0903, 0.1066],
        [0.0224, 0.0448, 0.0707, 0.0903, 0.1066, 0.1066],
    ),
    2032: (
        [0.0225, 0.0338, 0.0450, 0.0709, 0.0906, 0.1069],
        [0.0225, 0.0450, 0.0709, 0.0906, 0.1069, 0.1069],
    ),
    2033: (
        [0.0227, 0.0341, 0.0454, 0.0716, 0.0914, 0.1079],
        [0.0227, 0.0454, 0.0716, 0.0914, 0.1079, 0.1079],
    ),
    2034: (
        [0.0230, 0.0345, 0.0459, 0.0724, 0.0925, 0.1091],
        [0.0230, 0.0459, 0.0724, 0.0925, 0.1091, 0.1091],
    ),
    2035: (
        [0.0232, 0.0348, 0.0463, 0.0730, 0.0933, 0.1101],
        [0.0232, 0.0463, 0.0730, 0.0933, 0.1101, 0.1101],
    ),
}

BASE_2027_INITIAL = tuple(
    Fraction(Decimal(rate))
    for rate in ("0.0215", "0.0323", "0.0430", "0.0678", "0.0866", "0.1022")
)
BASE_2027_FINAL = tuple(
    Fraction(Decimal(rate))
    for rate in ("0.0215", "0.0430", "0.0678", "0.0866", "0.1022", "0.1022")
)
TRUSTEES_2050_EXCESS = Fraction(1_043, 1_036) - 1
TRUSTEES_2100_EXCESS = Fraction(1_041, 1_037) - 1


def _synthetic_tree(
    initial_values, final_values, phi_values, gdp_values, esi_values=None
):
    aca = {
        "required_contribution_percentage": {
            "initial": {"values": initial_values},
            "final": {"values": final_values},
        }
    }
    if esi_values is not None:
        aca["esi_affordability_percentage"] = {"values": esi_values}
    return ParameterNode(
        "root",
        data={
            "gov": {"aca": aca},
            "calibration": {
                "gov": {
                    "hhs": {
                        "cms": {
                            "phi_excluding_medigap_per_enrollee": {
                                "values": phi_values
                            },
                            "gdp_per_capita": {"values": gdp_values},
                        }
                    }
                }
            },
        },
    )


def _reference_round_half_up(rate: Fraction) -> float:
    """Independent half-up rounding of a rational rate to 0.0001."""
    bps = rate * 10_000
    whole = bps.numerator // bps.denominator
    remainder = bps - whole
    return (whole + (1 if remainder >= Fraction(1, 2) else 0)) / 10_000


def _reference_ratios():
    """Independent exact-rational reference calculation of 2028-2100 ratios
    without importing production interpolation helpers."""
    phi_base = Fraction(CMS_PHI_EXCLUDING_MEDIGAP[2026])
    gdp_base = Fraction(CMS_GDP_PER_CAPITA[2026])
    ratios = {}
    for year in range(2028, 2036):
        ref = year - 1
        ratios[year] = (Fraction(CMS_PHI_EXCLUDING_MEDIGAP[ref]) / phi_base) / (
            Fraction(CMS_GDP_PER_CAPITA[ref]) / gdp_base
        )
    short = (
        Fraction(CMS_PHI_EXCLUDING_MEDIGAP[2034], CMS_PHI_EXCLUDING_MEDIGAP[2033])
        / Fraction(CMS_GDP_PER_CAPITA[2034], CMS_GDP_PER_CAPITA[2033])
        - 1
    )
    ratio = ratios[2035]
    for year in range(2036, END_YEAR + 1):
        ref = year - 1
        if ref <= 2050:
            growth = short + (TRUSTEES_2050_EXCESS - short) * Fraction(
                ref - 2034, 2050 - 2034
            )
        else:
            growth = TRUSTEES_2050_EXCESS + (
                TRUSTEES_2100_EXCESS - TRUSTEES_2050_EXCESS
            ) * Fraction(ref - 2050, 2100 - 2050)
        ratio = ratio * (1 + growth)
        ratios[year] = ratio
    return ratios


# 1. CMS NHE transcription.


@pytest.mark.parametrize("year", CMS_YEARS)
def test_cms_phi_excluding_medigap_matches_table_17_row_61(year):
    assert (
        CMS.phi_excluding_medigap_per_enrollee(f"{year}-01-01")
        == CMS_PHI_EXCLUDING_MEDIGAP[year]
    )


@pytest.mark.parametrize("year", CMS_YEARS)
def test_cms_gdp_per_capita_matches_table_1_row_38(year):
    assert CMS.gdp_per_capita(f"{year}-01-01") == CMS_GDP_PER_CAPITA[year]


# 2. Published IRS anchors preserved untouched.


@pytest.mark.parametrize("name", ("initial", "final"))
def test_published_2014_through_2027_irs_anchors_are_untouched(name):
    yaml_path = (
        PARAMETER_DIR / "gov/aca/required_contribution_percentage" / f"{name}.yaml"
    )
    authored = yaml.safe_load(yaml_path.read_text())["values"]
    parameter = getattr(RCP, name)
    for date, expected in authored.items():
        instant_str = date.isoformat() if isinstance(date, datetime.date) else str(date)
        assert parameter(instant_str) == expected, f"{name}@{instant_str}"


# 3. Exact 2028-2035 CMS NHE ratios.


@pytest.mark.parametrize("year, expected", sorted(EXPECTED_NHE_TABLES.items()))
def test_2028_through_2035_match_hand_computed_nhe_ratios(year, expected):
    expected_initial, expected_final = expected
    assert RCP.initial(f"{year}-01-01") == expected_initial
    assert RCP.final(f"{year}-01-01") == expected_final


# 4. Long-range glide (2036-2100) and post-2100 hold.


def test_long_range_excess_growth_knots_are_multiplicative_and_immutable():
    assert dict(ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH) == {
        2050: Fraction(1_043, 1_036) - 1,
        2100: Fraction(1_041, 1_037) - 1,
    }
    with pytest.raises(TypeError):
        ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH[2050] = Fraction(0)


def test_2028_through_2100_match_independent_reference_and_invariants():
    ratios = _reference_ratios()
    previous_initial = RCP.initial("2027-01-01")
    previous_final = RCP.final("2027-01-01")

    for year in range(2028, END_YEAR + 1):
        ratio = ratios[year]
        expected_initial = [
            _reference_round_half_up(rate * ratio) for rate in BASE_2027_INITIAL
        ]
        expected_final = [
            _reference_round_half_up(rate * ratio) for rate in BASE_2027_FINAL
        ]
        actual_initial = RCP.initial(f"{year}-01-01")
        actual_final = RCP.final(f"{year}-01-01")

        assert actual_initial == expected_initial, year
        assert actual_final == expected_final, year
        # Monotonicity across years for every bracket.
        assert all(
            current >= prior for current, prior in zip(actual_initial, previous_initial)
        ), year
        assert all(
            current >= prior for current, prior in zip(actual_final, previous_final)
        ), year
        # Within-year tier structure: flat bottom/top, continuous interior edges, bounded.
        assert actual_initial[0] == actual_final[0], year
        assert actual_final[1] == actual_initial[2], year
        assert actual_final[2] == actual_initial[3], year
        assert actual_final[3] == actual_initial[4], year
        assert actual_final[4] == actual_initial[5] == actual_final[5], year
        assert all(low <= high for low, high in zip(actual_initial, actual_final)), year
        assert actual_final[-1] < 0.25, year

        previous_initial, previous_final = actual_initial, actual_final

    assert RCP.final("2036-01-01")[-1] == 0.1111
    assert RCP.final("2100-01-01")[-1] == 0.1617
    # Years after 2100 hold 2100's values.
    for post_year in (2101, 2150):
        assert RCP.initial(f"{post_year}-01-01") == RCP.initial("2100-01-01")
        assert RCP.final(f"{post_year}-01-01") == RCP.final("2100-01-01")


# 5. Half-up tie-breaking, precedence, and validation guards.


@pytest.mark.parametrize(
    "phi_pair, gdp_pair",
    [
        ((10_000, 10_025), (10_000, 10_000)),
        # Repeating intermediate decimal quotients (400/39, 401/39): exact
        # ratio is still 401/400 = 1.0025, so 0.0200 * ratio = 0.02005 must
        # round half-up to 0.0201 rather than 0.0200.
        ((400, 401), (39, 39)),
    ],
)
def test_exact_half_basis_point_rounds_up_even_with_repeating_denominators(
    phi_pair, gdp_pair
):
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0200, 0.0400]},
        final_values={"2027-01-01": [0.0200, 0.0600]},
        phi_values={"2026-01-01": phi_pair[0], "2027-01-01": phi_pair[1]},
        gdp_values={"2026-01-01": gdp_pair[0], "2027-01-01": gdp_pair[1]},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2028)
    rcp = tree.gov.aca.required_contribution_percentage
    assert rcp.initial("2028-01-01") == [0.0201, 0.0401]
    assert rcp.final("2028-01-01") == [0.0201, 0.0602]


def test_glide_exact_half_basis_point_rounds_up_without_float_drift():
    # 2033->2034 PHI growth of 1043/1036 with flat GDP matches the 2050
    # multiplicative knot (7/1036) exactly, so 2036 multiplies 0.0518 by
    # 1043/1036 = 0.05215 exactly, which must round half-up to 0.0522.
    tree = _synthetic_tree(
        initial_values={"2035-01-01": [0.0518]},
        final_values={"2035-01-01": [0.0518]},
        phi_values={"2033-01-01": 1_036, "2034-01-01": 1_043},
        gdp_values={"2033-01-01": 1, "2034-01-01": 1},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2036)
    rcp = tree.gov.aca.required_contribution_percentage
    assert rcp.initial("2036-01-01") == [0.0522]
    assert rcp.final("2036-01-01") == [0.0522]


def test_reextending_already_projected_tree_preserves_published_anchor():
    # Extending through 2028 and then through 2029 must keep splicing from
    # the published 2027 anchor (10.47% in 2029), not re-anchor on rounded
    # 2028 (which would drift to 10.48%).
    phi_values = {
        f"{year}-01-01": CMS_PHI_EXCLUDING_MEDIGAP[year] for year in (2026, 2027, 2028)
    }
    gdp_values = {
        f"{year}-01-01": CMS_GDP_PER_CAPITA[year] for year in (2026, 2027, 2028)
    }
    base = {"2027-01-01": [0.0215, 0.0323, 0.043, 0.0678, 0.0866, 0.1022]}
    base_final = {"2027-01-01": [0.0215, 0.043, 0.0678, 0.0866, 0.1022, 0.1022]}

    stepwise = _synthetic_tree(base, base_final, phi_values, gdp_values)
    extend_aca_required_contribution_percentage(stepwise, end_year=2028)
    extend_aca_required_contribution_percentage(stepwise, end_year=2029)

    direct = _synthetic_tree(base, base_final, phi_values, gdp_values)
    extend_aca_required_contribution_percentage(direct, end_year=2029)

    s_rcp = stepwise.gov.aca.required_contribution_percentage
    d_rcp = direct.gov.aca.required_contribution_percentage
    for year in (2027, 2028, 2029):
        assert s_rcp.initial(f"{year}-01-01") == d_rcp.initial(f"{year}-01-01")
        assert s_rcp.final(f"{year}-01-01") == d_rcp.final(f"{year}-01-01")
    assert s_rcp.final("2029-01-01")[-1] == 0.1047

    # Calling with an earlier end_year does not truncate existing later projections.
    extend_aca_required_contribution_percentage(stepwise, end_year=2028)
    assert s_rcp.final("2029-01-01")[-1] == 0.1047

    # Calling again on a clone with a bounded 2029 reform leaves the reform intact.
    reformed_clone = stepwise.clone()
    c_rcp = reformed_clone.gov.aca.required_contribution_percentage
    c_rcp.final.update(
        period="year:2029-01-01:1",
        value=[0.0, 0.02, 0.04, 0.06, 0.085, 0.085],
    )
    extend_aca_required_contribution_percentage(reformed_clone, end_year=2029)
    assert c_rcp.final("2029-01-01")[-1] == 0.085


def test_newly_published_year_takes_precedence_and_reanchors_later_years():
    # Adding a published 2028 table keeps 2028 untouched and splices 2029 from
    # 2028 using reference year 2028 / 2027.
    tree = _synthetic_tree(
        initial_values={
            "2027-01-01": [0.0215],
            "2028-01-01": [0.0250],
        },
        final_values={
            "2027-01-01": [0.1022],
            "2028-01-01": [0.1000],
        },
        phi_values={"2026-01-01": 9_000, "2027-01-01": 10_000, "2028-01-01": 11_000},
        gdp_values={"2026-01-01": 90_000, "2027-01-01": 100_000, "2028-01-01": 100_000},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2029)
    rcp = tree.gov.aca.required_contribution_percentage
    assert rcp.initial("2028-01-01") == [0.0250]
    assert rcp.final("2028-01-01") == [0.1000]
    assert rcp.initial("2029-01-01") == [0.0275]
    assert rcp.final("2029-01-01") == [0.1100]


def test_zero_cms_value_is_rejected_before_mutating_targets():
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0215]},
        final_values={"2027-01-01": [0.1022]},
        phi_values={"2026-01-01": 9_222, "2027-01-01": 9_659},
        gdp_values={"2026-01-01": 93_752, "2027-01-01": 0},
    )
    with pytest.raises(ValueError, match="positive and finite"):
        extend_aca_required_contribution_percentage(tree, end_year=2028)
    rcp = tree.gov.aca.required_contribution_percentage
    assert len(rcp.initial.values_list) == 1
    assert len(rcp.final.values_list) == 1


def test_omitted_interior_cms_year_is_rejected_without_carry_forward():
    # Core's as-of lookup would carry 2026 forward onto 2027 if unchecked;
    # explicit January 1 validation must reject the gap before writing.
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0215]},
        final_values={"2027-01-01": [0.1022]},
        phi_values={"2026-01-01": 9_222, "2028-01-01": 10_135},
        gdp_values={"2026-01-01": 93_752, "2027-01-01": 97_171, "2028-01-01": 100_528},
    )
    with pytest.raises(
        ValueError, match="missing an explicit observation on 2027-01-01"
    ):
        extend_aca_required_contribution_percentage(tree, end_year=2029)
    rcp = tree.gov.aca.required_contribution_percentage
    assert len(rcp.initial.values_list) == 1
    assert len(rcp.final.values_list) == 1


def test_invalid_final_rate_is_rejected_before_mutating_initial():
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0215]},
        final_values={"2027-01-01": [-0.01]},
        phi_values={"2026-01-01": 9_222, "2027-01-01": 9_659},
        gdp_values={"2026-01-01": 93_752, "2027-01-01": 97_171},
    )
    with pytest.raises(ValueError, match="invalid rate"):
        extend_aca_required_contribution_percentage(tree, end_year=2028)
    rcp = tree.gov.aca.required_contribution_percentage
    assert len(rcp.initial.values_list) == 1
    assert len(rcp.final.values_list) == 1


def test_already_covered_end_year_leaves_parameter_untouched():
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0215]},
        final_values={"2027-01-01": [0.1022]},
        phi_values={"2026-01-01": 9_222, "2027-01-01": 9_659},
        gdp_values={"2026-01-01": 93_752, "2027-01-01": 97_171},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2027)
    rcp = tree.gov.aca.required_contribution_percentage
    assert len(rcp.initial.values_list) == 1
    assert len(rcp.final.values_list) == 1


# 6. Reform and contrib isolation.


ARPA_THRESHOLDS = [0, 1.5, 2.0, 2.5, 3.0, 4.0]
ARPA_INITIAL = [0, 0, 0.02, 0.04, 0.06]
ARPA_FINAL = [0, 0.02, 0.04, 0.06, 0.085]


@pytest.mark.parametrize(
    "period_key, overridden_from_2100",
    [
        ("2027-01-01.2099-12-31", False),
        ("2027-01-01", True),
    ],
)
def test_arpa_style_reform_overrides_extended_2028_plus_schedule(
    period_key, overridden_from_2100
):
    reform = Reform.from_dict(
        {
            "gov.aca.required_contribution_percentage.threshold": {
                period_key: ARPA_THRESHOLDS
            },
            "gov.aca.required_contribution_percentage.initial": {
                period_key: ARPA_INITIAL
            },
            "gov.aca.required_contribution_percentage.final": {period_key: ARPA_FINAL},
        },
        country_id="us",
    )
    derived = system.derive_reform_system((reform,))
    reformed_rcp = derived.parameters.gov.aca.required_contribution_percentage

    # 2026 baseline untouched; 2027-2099 completely overridden by reform.
    assert reformed_rcp.initial("2026-01-01") == RCP.initial("2026-01-01")
    for year in (2027, 2028, 2030, 2035, 2036, 2050, 2099):
        assert reformed_rcp.initial(f"{year}-01-01") == ARPA_INITIAL
        assert reformed_rcp.final(f"{year}-01-01") == ARPA_FINAL
    if overridden_from_2100:
        for post_year in (2100, 2101, 2150):
            assert reformed_rcp.initial(f"{post_year}-01-01") == ARPA_INITIAL
            assert reformed_rcp.final(f"{post_year}-01-01") == ARPA_FINAL
    else:
        # Bounded 2027-2099 override restores the baseline rates on 2100-01-01.
        assert reformed_rcp.initial("2100-01-01") == RCP.initial("2100-01-01")
        assert reformed_rcp.final("2100-01-01") == RCP.final("2100-01-01")

    # Baseline system remains unmutated.
    assert RCP.final("2028-01-01")[-1] == 0.1033
    assert RCP.final("2035-01-01")[-1] == 0.1101
    del derived, reformed_rcp
    gc.collect()


def test_future_dated_reform_preserves_2028_indexing_before_reform_start():
    reform = Reform.from_dict(
        {
            "gov.aca.required_contribution_percentage.threshold": {
                "2029-01-01.2099-12-31": ARPA_THRESHOLDS
            },
            "gov.aca.required_contribution_percentage.initial": {
                "2029-01-01.2099-12-31": ARPA_INITIAL
            },
            "gov.aca.required_contribution_percentage.final": {
                "2029-01-01.2099-12-31": ARPA_FINAL
            },
        },
        country_id="us",
    )
    derived = system.derive_reform_system((reform,))
    reformed_rcp = derived.parameters.gov.aca.required_contribution_percentage

    assert reformed_rcp.final("2027-01-01")[-1] == 0.1022
    assert reformed_rcp.final("2028-01-01")[-1] == 0.1033
    for year in (2029, 2035, 2099):
        assert reformed_rcp.initial(f"{year}-01-01") == ARPA_INITIAL
        assert reformed_rcp.final(f"{year}-01-01") == ARPA_FINAL
    assert reformed_rcp.initial("2100-01-01") == RCP.initial("2100-01-01")
    assert reformed_rcp.final("2100-01-01") == RCP.final("2100-01-01")
    del derived, reformed_rcp
    gc.collect()


def test_arpa_reform_simulation_computes_reformed_rates_in_2028_and_2035():
    reform = Reform.from_dict(
        {
            "gov.aca.required_contribution_percentage.threshold": {
                "2027-01-01.2100-12-31": ARPA_THRESHOLDS
            },
            "gov.aca.required_contribution_percentage.initial": {
                "2027-01-01.2100-12-31": ARPA_INITIAL
            },
            "gov.aca.required_contribution_percentage.final": {
                "2027-01-01.2100-12-31": ARPA_FINAL
            },
        },
        country_id="us",
    )
    situation = {
        "people": {"adult": {"age": {2028: 40, 2035: 40}}},
        "tax_units": {
            "tu": {
                "members": ["adult"],
                "aca_magi_fraction": {2028: 4.0, 2035: 4.0},
            }
        },
        "households": {
            "hh": {"members": ["adult"], "state_code": {2028: "TX", 2035: "TX"}}
        },
    }
    baseline_sim = Simulation(situation=situation)
    reformed_sim = Simulation(reform=reform, situation=situation)

    assert baseline_sim.calculate("aca_required_contribution_percentage", 2028)[
        0
    ] == pytest.approx(0.1033, abs=1e-6)
    assert baseline_sim.calculate("aca_required_contribution_percentage", 2035)[
        0
    ] == pytest.approx(0.1101, abs=1e-6)
    assert reformed_sim.calculate("aca_required_contribution_percentage", 2028)[
        0
    ] == pytest.approx(0.085, abs=1e-6)
    assert reformed_sim.calculate("aca_required_contribution_percentage", 2035)[
        0
    ] == pytest.approx(0.085, abs=1e-6)
    del baseline_sim, reformed_sim
    gc.collect()


@pytest.mark.parametrize(
    "contrib_name",
    (
        "ptc_700_fpl_cliff",
        "ptc_additional_bracket",
        "ptc_simplified_bracket",
    ),
)
def test_contrib_aca_bracket_reforms_are_not_mutated(contrib_name):
    brackets = getattr(PARAMETERS.gov.contrib.aca, contrib_name).brackets
    assert list(brackets("2028-01-01").amounts) == list(brackets("2027-01-01").amounts)
    assert list(brackets("2035-01-01").amounts) == list(brackets("2027-01-01").amounts)
    assert list(brackets("2028-01-01").thresholds) == list(
        brackets("2027-01-01").thresholds
    )
    assert list(brackets("2035-01-01").thresholds) == list(
        brackets("2027-01-01").thresholds
    )


def test_esi_affordability_published_rates_projections_and_hold():
    esi = PARAMETERS.gov.aca.esi_affordability_percentage
    path = PARAMETER_DIR / "gov/aca/esi_affordability_percentage.yaml"
    for date, expected in yaml.safe_load(path.read_text())["values"].items():
        assert esi(str(date)) == expected, date

    # Section 36B(c)(2)(C)(iv) uses the table's indexing method on the
    # separate 2027 rate published in Rev. Proc. 2026-26 section 3.02.
    for year, ratio in _reference_ratios().items():
        expected = _reference_round_half_up(Fraction("0.1022") * ratio)
        assert esi(f"{year}-01-01") == expected, year

    assert esi("2028-01-01") == 0.1033
    assert esi("2029-01-01") == 0.1047
    assert esi("2030-01-01") == 0.1056
    assert esi("2035-01-01") == 0.1101
    assert esi("2050-01-01") == 0.1239
    assert esi("2100-01-01") == 0.1617
    for year in (2101, 2150):
        assert esi(f"{year}-01-01") == esi("2100-01-01")


def test_esi_affordability_newly_published_rate_reanchors_later_years():
    tree = _synthetic_tree(
        initial_values={"2027-01-01": [0.0215]},
        final_values={"2027-01-01": [0.1022]},
        phi_values={"2026-01-01": 9_000, "2027-01-01": 10_000, "2028-01-01": 11_000},
        gdp_values={"2026-01-01": 90_000, "2027-01-01": 100_000, "2028-01-01": 100_000},
        esi_values={"2027-01-01": 0.1022, "2028-01-01": 0.1000},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2029)
    esi = tree.gov.aca.esi_affordability_percentage
    assert esi("2028-01-01") == 0.1000
    # With GDP flat, 0.1000 x 11,000 / 10,000 = 0.1100.
    assert esi("2029-01-01") == 0.1100


def test_esi_affordability_is_independent_of_credit_table_rates():
    tree = _synthetic_tree(
        initial_values={"2027-01-01": ARPA_INITIAL},
        final_values={"2027-01-01": ARPA_FINAL},
        phi_values={"2026-01-01": 9_222, "2027-01-01": 9_659},
        gdp_values={"2026-01-01": 93_752, "2027-01-01": 97_171},
        esi_values={"2027-01-01": 0.1022},
    )
    extend_aca_required_contribution_percentage(tree, end_year=2028)
    assert tree.gov.aca.esi_affordability_percentage("2028-01-01") == 0.1033
