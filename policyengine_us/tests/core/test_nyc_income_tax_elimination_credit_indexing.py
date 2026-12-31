"""Cost-of-living indexing of the NYC income tax elimination credit thresholds.

Tax Law § 1310(h)(1)(B)(iii): for taxable years beginning on or after
January 1, 2026, the commissioner multiplies the statutory income thresholds
by one plus the cost-of-living adjustment, "the percentage by which the
consumer price index for the preceding calendar year exceeds the consumer
price index for calendar year two thousand twenty-four". Section
1310(h)(3)(A) makes a calendar year's index the average CPI-U for all urban
consumers over the twelve months ending August 31 of that year. The statute
prescribes no rounding.

The model computes the adjustment in
``parameter_calculations/price_indexes.py``
(``get_nyc_income_tax_elimination_credit_cola``), calculates the index it
rests on (``nyc_credit_index`` in ``parameter_calculations/statutory_indexes.py``),
and core's base-mode uprating projects the thresholds from the statutory 2025
amounts. These tests
check:

(a) the 2026 thresholds on the live parameters against a factor computed here
    by hand from the 24 monthly CPI-U values in ``cpi_u.yaml``;
(b) the adjustment's window semantics on fixed synthetic series, plus
    property-based invariants;
(c) that every projected year scales the statutory amounts by one plus that
    year's adjustment, with one factor shared by every bracket and filing
    status, rather than chaining from the prior year;
(d) that the thresholds, which count dependents, never move;
(e) the Oregon Kids' Credit adjustment, which now shares the same window
    helper, at its tax year 2026 value.
"""

from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_us.parameter_calculations.price_indexes import (
    get_nyc_income_tax_elimination_credit_cola,
    get_or_ctc_cola,
)
from policyengine_us.system import system
from policyengine_us.tests.core.parameter_trees import built_tree

NYC_CREDITS = system.parameters.gov.local.ny.nyc.tax.income.credits
# The shipped index's ``calculated`` block, through 2030.
INDEX_THROUGH_2030 = {
    **NYC_CREDITS.income_tax_elimination.cpi.metadata["calculated"],
    "arguments": {"end_year": 2030},
}
THRESHOLDS = NYC_CREDITS.income_tax_elimination.income_threshold
CPI_U = system.parameters.gov.bls.cpi.cpi_u

# Statutory tax year 2025 thresholds keyed by number of dependents; the last
# entry in each table applies to that many dependents "or more".
# Tax Law § 1310(h)(1)(B)(i): joint filers and qualified surviving spouses.
JOINT_OR_SURVIVING_SPOUSE_THRESHOLDS = {
    1: 36_789,
    2: 46_350,
    3: 54_545,
    4: 61_071,
    5: 68_403,
    6: 75_204,
    7: 91_902,
}
# Tax Law § 1310(h)(1)(B)(ii): single, married filing separately and head of
# household filers.
SINGLE_SEPARATE_OR_HEAD_THRESHOLDS = {
    1: 31_503,
    2: 36_824,
    3: 46_512,
    4: 53_711,
    5: 59_928,
    6: 65_712,
    7: 74_565,
    8: 88_361,
}
STATUTORY_THRESHOLDS = {
    "joint": JOINT_OR_SURVIVING_SPOUSE_THRESHOLDS,
    "surviving_spouse": JOINT_OR_SURVIVING_SPOUSE_THRESHOLDS,
    "single": SINGLE_SEPARATE_OR_HEAD_THRESHOLDS,
    "separate": SINGLE_SEPARATE_OR_HEAD_THRESHOLDS,
    "head_of_household": SINGLE_SEPARATE_OR_HEAD_THRESHOLDS,
}

# BLS CUUR0000SA0 monthly values (not seasonally adjusted), retrieved
# November 5, 2026: https://data.bls.gov/timeseries/CUUR0000SA0.
# Compute the factor independently of the model's averaging helper.
# Calendar year 2024 index (§ 1310(h)(3)(A)): September 2023 - August 2024.
CPI_U_SEPTEMBER_2023_TO_AUGUST_2024 = (
    ("2023-09-01", "307.789"),
    ("2023-10-01", "307.671"),
    ("2023-11-01", "307.051"),
    ("2023-12-01", "306.746"),
    ("2024-01-01", "308.417"),
    ("2024-02-01", "310.326"),
    ("2024-03-01", "312.332"),
    ("2024-04-01", "313.548"),
    ("2024-05-01", "314.069"),
    ("2024-06-01", "314.175"),
    ("2024-07-01", "314.540"),
    ("2024-08-01", "314.796"),
)
# Calendar year 2025 index: September 2024 - August 2025.
CPI_U_SEPTEMBER_2024_TO_AUGUST_2025 = (
    ("2024-09-01", "315.301"),
    ("2024-10-01", "315.664"),
    ("2024-11-01", "315.493"),
    ("2024-12-01", "315.605"),
    ("2025-01-01", "317.671"),
    ("2025-02-01", "319.082"),
    ("2025-03-01", "319.799"),
    ("2025-04-01", "320.795"),
    ("2025-05-01", "321.465"),
    ("2025-06-01", "322.561"),
    ("2025-07-01", "323.048"),
    ("2025-08-01", "323.976"),
)
# The twelve values sum to 3,731.460 (average 310.955) for 2024 and 3,830.460
# (average 319.205) for 2025. Both averages divide by 12, so the tax year 2026
# factor is the ratio of the sums:
#   3,830.460 / 3,731.460 = 63,841 / 62,191 = 1.0265311701050...
# a cost-of-living adjustment of about 2.6531%.
FACTOR_2026 = Fraction(63_841, 62_191)
FACTOR_2026_DECIMAL = 1.0265311701050


def _twelve_month_sum(months):
    return sum(Fraction(value) for _, value in months)


def test_transcribed_cpi_u_values_match_the_parameter_file():
    for month, value in (
        CPI_U_SEPTEMBER_2023_TO_AUGUST_2024 + CPI_U_SEPTEMBER_2024_TO_AUGUST_2025
    ):
        assert CPI_U(month) == float(value), month


def test_hand_computed_2026_factor():
    sum_2024 = _twelve_month_sum(CPI_U_SEPTEMBER_2023_TO_AUGUST_2024)
    sum_2025 = _twelve_month_sum(CPI_U_SEPTEMBER_2024_TO_AUGUST_2025)
    assert sum_2024 == Fraction("3731.460")
    assert sum_2025 == Fraction("3830.460")
    assert (sum_2025 / 12) / (sum_2024 / 12) == FACTOR_2026
    assert float(FACTOR_2026) == pytest.approx(FACTOR_2026_DECIMAL, abs=1e-13)
    # The model's adjustment agrees with the hand computation.
    cola = get_nyc_income_tax_elimination_credit_cola(system.parameters, 2026)
    assert cola == pytest.approx(float(FACTOR_2026 - 1), rel=1e-12)


def _brackets(status):
    """Pair each bracket of a filing status with its statutory row."""
    scale = THRESHOLDS.children[status]
    statutory = STATUTORY_THRESHOLDS[status]
    assert len(scale.brackets) == len(statutory)
    return list(zip(scale.brackets, statutory.items()))


def test_every_filing_status_is_covered():
    assert set(THRESHOLDS.children) == set(STATUTORY_THRESHOLDS)


@pytest.mark.parametrize("status", sorted(STATUTORY_THRESHOLDS))
def test_2025_thresholds_are_the_statutory_amounts(status):
    for bracket, (dependents, amount) in _brackets(status):
        assert bracket.threshold("2025-01-01") == dependents
        assert bracket.amount("2025-01-01") == amount


@pytest.mark.parametrize("status", sorted(STATUTORY_THRESHOLDS))
def test_2026_thresholds_apply_the_hand_computed_factor(status):
    # The statute prescribes no rounding, so each threshold is the exact
    # product: $36,789 becomes $37,765.0552, not a whole-dollar amount.
    for bracket, (dependents, amount) in _brackets(status):
        expected = amount * FACTOR_2026
        assert expected.denominator != 1
        assert bracket.amount("2026-01-01") == pytest.approx(
            float(expected), rel=1e-12
        ), (status, dependents)
        # 2026 dependent keys are unchanged.
        assert bracket.threshold("2026-01-01") == dependents


# Synthetic CPI-U series for the adjustment's window semantics.


def _parameters_for_series(values, projection_values):
    """A minimal tree with separate monthly and tax-year CPI-U series."""
    cpi_u = Parameter("cpi_u", data=dict(values))
    bls = SimpleNamespace(
        cpi=SimpleNamespace(
            cpi_u=cpi_u,
            tax_year_projection=SimpleNamespace(
                cpi_u=Parameter("cpi_u_projection", data=dict(projection_values))
            ),
        )
    )
    return SimpleNamespace(gov=SimpleNamespace(bls=bls))


def _nyc_cola_on_series(values, tax_year, projection_values=None):
    if projection_values is None:
        projection_values = _tax_year_projection()
    parameters = _parameters_for_series(values, projection_values)
    return get_nyc_income_tax_elimination_credit_cola(parameters, tax_year)


def _monthly(values, start_year, start_month, end_year, end_month, level):
    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        values[f"{year}-{month:02d}-01"] = level
        month += 1
        if month == 13:
            year, month = year + 1, 1


def _base_series():
    """Synthetic series shaped like the live one.

    The 2024 index window (September 2023 - August 2024) averages 300: six
    months at 294, then six at 306. The 2025 window (September 2024 - August
    2025) averages 324: six months at 318, then six at 330. August 2023 sits
    just before the 2024 window at 250, so a window shifted by a month lands
    elsewhere. Monthly observations end in August 2025; annual projection
    points follow at February instants.
    """
    values = {"2023-08-01": 250}
    _monthly(values, 2023, 9, 2024, 2, 294)
    _monthly(values, 2024, 3, 2024, 8, 306)
    _monthly(values, 2024, 9, 2025, 2, 318)
    _monthly(values, 2025, 3, 2025, 8, 330)
    values["2026-02-01"] = 339
    values["2027-02-01"] = 351
    return values


def _tax_year_projection():
    """Window averages keyed by tax year, unlike February calendar averages.

    The projection puts the last observed window (tax year 2026) at 162,
    half its observed 324, so growth and level readings give different
    answers: 324 x 172 / 162 = 344 and 324 x 179 / 162 = 358.
    """
    return {"2026-01-01": 162, "2027-01-01": 172, "2028-01-01": 179}


def test_cola_fully_observed_window_averages_monthly_data():
    # Tax year 2026 compares the 2025 index (324) with the 2024 index (300).
    # Windows shifted one month earlier would give 323 / 300 (window) or
    # 324 / 295.33 (base), so only September - August windows pass.
    assert _nyc_cola_on_series(_base_series(), 2026) == pytest.approx(24 / 300)
    # Tax year 2025 compares the 2024 index with itself.
    assert _nyc_cola_on_series(_base_series(), 2025) == 0


def test_cola_unobserved_window_grows_at_the_tax_year_projection_rate():
    # The tax year 2027 window (September 2025 - August 2026) has no observed
    # month, so the 2025 index (324) grows at the tax-year projection's
    # rate: 324 x 172 / 162 = 344. The February 2026 calendar-year
    # projection is deliberately different (339); averaging the raw instants
    # would give (5 * 330 + 7 * 339) / 12 = 335.25, and reading the
    # projection as a level would give 172.
    assert _nyc_cola_on_series(_base_series(), 2027) == pytest.approx(44 / 300)
    # Tax year 2028 applies its own projected growth, 324 x 179 / 162 = 358,
    # not February 2027 (351).
    assert _nyc_cola_on_series(_base_series(), 2028) == pytest.approx(58 / 300)


def test_cola_partial_window_carries_last_observation_flat():
    # A refresh adds September - December 2025 (330, 332, 334, 336) but not
    # yet February 2026, which still holds the 339 projection. The tax year
    # 2027 window averages the four observations with an eight-month tail at
    # the December level: (1,332 + 8 * 336) / 12 = 335. Averaging only the
    # observed months (333), reading the raw instants (336.75) or reading the
    # tax-year projection (344) would each give a different answer.
    values = _base_series()
    values.update(
        {"2025-09-01": 330, "2025-10-01": 332, "2025-11-01": 334, "2025-12-01": 336}
    )
    assert _nyc_cola_on_series(values, 2027) == pytest.approx(35 / 300)
    # The completed tax year 2026 window is unaffected.
    assert _nyc_cola_on_series(values, 2026) == pytest.approx(24 / 300)
    # The tax year 2027 window is now the last with an observed month, so
    # tax year 2028 grows from its 335 at the projection's 2027-2028 rate:
    # 335 x 179 / 172 = 348.63.
    assert _nyc_cola_on_series(values, 2028) == pytest.approx(335 * 179 / 172 / 300 - 1)


def test_cola_partial_window_treats_an_observed_february_as_an_observation():
    # A refresh reaching June 2026 overwrites the February 2026 projection
    # (339) with an observation (342). The window averages five months at
    # 333, February at 342, March - June at 345 and a two-month tail at 345:
    # (1,665 + 342 + 1,380 + 690) / 12 = 339.75. Reading the February
    # instant as the year's projection would give 342.
    values = _base_series()
    _monthly(values, 2025, 9, 2026, 1, 333)
    values["2026-02-01"] = 342
    _monthly(values, 2026, 3, 2026, 6, 345)
    assert _nyc_cola_on_series(values, 2027) == pytest.approx(39.75 / 300)


def test_cola_floors_at_zero_when_the_index_falls_below_2024():
    # Deflation: the 2025 index (297) is below the 2024 index (300), so the
    # adjustment is zero rather than negative and thresholds cannot fall
    # below the statutory amounts.
    values = _base_series()
    _monthly(values, 2024, 9, 2025, 8, 297)
    assert _nyc_cola_on_series(values, 2026) == 0
    # A projected fall also floors at zero, even though the calendar-year
    # projection remains above the 2024 index: 297 x 160 / 162 = 293.33.
    projections = {**_tax_year_projection(), "2027-01-01": 160}
    assert _nyc_cola_on_series(values, 2027, projections) == 0
    # An index exactly equal to the 2024 index gives zero too.
    _monthly(values, 2024, 9, 2025, 8, 300)
    assert _nyc_cola_on_series(values, 2026) == 0


BASE_WINDOW_MONTHS = [(2023, month) for month in range(9, 13)] + [
    (2024, month) for month in range(1, 9)
]
WINDOW_2025_MONTHS = [(2024, month) for month in range(9, 13)] + [
    (2025, month) for month in range(1, 9)
]
CPI_LEVELS = st.floats(min_value=50, max_value=1_000)


@settings(max_examples=200, deadline=None, derandomize=True, database=None)
@given(
    base_window=st.lists(CPI_LEVELS, min_size=12, max_size=12),
    window_2025=st.lists(CPI_LEVELS, min_size=12, max_size=12),
    calendar_projections=st.lists(CPI_LEVELS, min_size=2, max_size=2),
    tax_year_projections=st.lists(CPI_LEVELS, min_size=3, max_size=3),
    scale=st.floats(min_value=0.01, max_value=100),
    projection_scale=st.floats(min_value=0.01, max_value=100),
)
def test_cola_invariants(
    base_window,
    window_2025,
    calendar_projections,
    tax_year_projections,
    scale,
    projection_scale,
):
    """Invariants for any CPI-U series observed through August 2025.

    1. The adjustment is the plain ratio of twelve-month averages less one,
       floored at zero. A window with no observed month takes the 2025
       average times the tax-year projection's growth since tax year 2026.
    2. It is never negative.
    3. It is unit-free: rescaling the whole series leaves it unchanged, and
       so does rescaling the tax-year projection alone.
    """
    values = {}
    for (year, month), level in zip(
        BASE_WINDOW_MONTHS + WINDOW_2025_MONTHS, base_window + window_2025
    ):
        values[f"{year}-{month:02d}-01"] = level
    values["2026-02-01"], values["2027-02-01"] = calendar_projections
    projection_values = dict(
        zip(("2026-01-01", "2027-01-01", "2028-01-01"), tax_year_projections)
    )
    index_2024 = sum(base_window) / 12
    index_2025 = sum(window_2025) / 12
    projected_2026, projected_2027, projected_2028 = tax_year_projections
    expected = {
        2026: max(index_2025 / index_2024 - 1, 0),
        2027: max(index_2025 * projected_2027 / projected_2026 / index_2024 - 1, 0),
        2028: max(index_2025 * projected_2028 / projected_2026 / index_2024 - 1, 0),
    }
    parameters = _parameters_for_series(values, projection_values)
    scaled_parameters = _parameters_for_series(
        {instant: level * scale for instant, level in values.items()},
        {instant: level * scale for instant, level in projection_values.items()},
    )
    rescaled_projection_parameters = _parameters_for_series(
        values,
        {
            instant: level * projection_scale
            for instant, level in projection_values.items()
        },
    )
    for tax_year, expected_cola in expected.items():
        cola = get_nyc_income_tax_elimination_credit_cola(parameters, tax_year)
        assert cola >= 0
        assert cola == pytest.approx(expected_cola, rel=1e-9, abs=1e-12)
        for other_parameters in (scaled_parameters, rescaled_projection_parameters):
            other_cola = get_nyc_income_tax_elimination_credit_cola(
                other_parameters, tax_year
            )
            assert other_cola == pytest.approx(cola, rel=1e-9, abs=1e-12)


# Projection on the live parameters: every year from the statutory base.

PROJECTED_YEARS = (2026, 2027, 2028, 2029, 2030, 2035, 2036, 2040, 2050, 2075, 2099)


@pytest.mark.parametrize("year", PROJECTED_YEARS + (2100,))
def test_projected_thresholds_scale_statutory_amounts_by_one_factor(year):
    """threshold(year) / statutory amount == 1 + COLA(year) for every bracket.

    Chaining from the prior year would compound the factors, and rounding
    would perturb brackets differently; either breaks this identity.
    """
    factor = 1 + get_nyc_income_tax_elimination_credit_cola(system.parameters, year)
    ratios = []
    for status in STATUTORY_THRESHOLDS:
        for bracket, (dependents, amount) in _brackets(status):
            ratio = bracket.amount(f"{year}-01-01") / amount
            assert ratio == pytest.approx(factor, rel=1e-12), (status, dependents)
            ratios.append(ratio)
    assert len(ratios) == 2 * 7 + 3 * 8
    assert max(ratios) - min(ratios) <= 1e-12 * factor


def test_thresholds_hold_their_last_projected_value_after_2100():
    for status in STATUTORY_THRESHOLDS:
        for bracket, _ in _brackets(status):
            assert bracket.amount("2150-01-01") == bracket.amount("2100-01-01")


@pytest.mark.parametrize("year", (2025,) + PROJECTED_YEARS + (2100, 2150))
def test_bracket_thresholds_count_dependents_in_every_year(year):
    """Only the income amounts index; the dependent counts never move.

    gov/local propagates metadata to its children, so a scale-level uprating
    would reach these thresholds too; each amount carries its own instead.
    """
    for status in STATUTORY_THRESHOLDS:
        for bracket, (dependents, _) in _brackets(status):
            assert bracket.threshold(f"{year}-01-01") == dependents, status
            assert "uprating" not in bracket.threshold.metadata, status


# Projection on a synthetic parameter tree, exercising behaviour the live
# series cannot reach: deflation and a published value.


THRESHOLD_DIR = (
    Path(__file__).parents[2]
    / "parameters/gov/local/ny/nyc/tax/income/credits/income_tax_elimination"
    / "income_threshold"
)


def _shipped_amount_uprating(status):
    """The uprating each bracket amount carries in ``status``'s YAML file."""
    brackets = yaml.safe_load((THRESHOLD_DIR / f"{status}.yaml").read_text())[
        "brackets"
    ]
    upratings = [bracket["amount"]["metadata"]["uprating"] for bracket in brackets]
    assert all(uprating == upratings[0] for uprating in upratings), status
    return upratings[0]


def _synthetic_threshold_parameters(cpi_values, projection_values, published=None):
    """A tree holding synthetic CPI-U series and the statutory thresholds.

    ``published`` maps (status, dependents) to {year: value} entries encoded
    after 2025, as a Department of Taxation and Finance publication would be.
    Each amount carries the uprating its shipped YAML file gives it.
    """
    published = published or {}
    data = {}
    for status, statutory in STATUTORY_THRESHOLDS.items():
        uprating = _shipped_amount_uprating(status)
        brackets = []
        for dependents, amount in statutory.items():
            amounts = {"2025-01-01": amount}
            for year, value in published.get((status, dependents), {}).items():
                amounts[f"{year}-01-01"] = value
            brackets.append(
                {
                    "threshold": {"2025-01-01": dependents},
                    "amount": {"values": amounts, "metadata": {"uprating": uprating}},
                }
            )
        data[status] = {
            "metadata": {
                "type": "single_amount",
                "threshold_unit": "dependent",
                "amount_unit": "currency-USD",
            },
            "brackets": brackets,
        }
    parameters = ParameterNode(
        "",
        data={
            "gov": {
                "bls": {
                    "cpi": {
                        "cpi_u": {"values": cpi_values},
                        "tax_year_projection": {"cpi_u": {"values": projection_values}},
                    }
                },
                "local": {
                    "ny": {
                        "nyc": {
                            "tax": {
                                "income": {
                                    "credits": {
                                        "income_tax_elimination": {
                                            "cpi": {
                                                "values": {"2025-01-01": None},
                                                "metadata": {
                                                    "calculated": INDEX_THROUGH_2030
                                                },
                                            },
                                            "income_threshold": data,
                                        }
                                    }
                                }
                            }
                        }
                    }
                },
            }
        },
        # A file in this package, so the tree may name this package's function.
        file_path=__file__,
    )
    built_tree(parameters)
    credit = parameters.gov.local.ny.nyc.tax.income.credits.income_tax_elimination
    return parameters, credit.income_threshold


def _rising_then_falling_series():
    """2024 index 300; 2025 index 330; distinct calendar-year projections."""
    values = {}
    _monthly(values, 2023, 9, 2024, 8, 300)
    _monthly(values, 2024, 9, 2025, 8, 330)
    values["2026-02-01"] = 370
    values["2027-02-01"] = 290
    values["2028-02-01"] = 325
    return values


def _rising_then_falling_projections():
    """Half the level of the indices they produce from the 2025 index (330).

    Tax year 2026 sits at 165, so 2027 gives 330 x 180 / 165 = 360, 2028
    gives 330 x 135 / 165 = 270 and 2029 gives 330 x 157.5 / 165 = 315.
    """
    return {
        "2026-01-01": 165,
        "2027-01-01": 180,
        "2028-01-01": 135,
        "2029-01-01": 157.5,
    }


def test_base_mode_recomputes_each_year_from_the_statutory_amounts():
    # Adjustments: 2026 +10%, 2027 +20%, 2028 floored at 0 (index 270 below
    # 300), 2029 +5%, and 2030 +5% (the last projection point persists).
    # Thresholds may fall from one year to the next, since each adjustment
    # measures against 2024 rather than the prior year, but never below the
    # statutory amounts.
    _, thresholds = _synthetic_threshold_parameters(
        _rising_then_falling_series(), _rising_then_falling_projections()
    )
    factors = {2025: 1, 2026: 1.1, 2027: 1.2, 2028: 1, 2029: 1.05, 2030: 1.05}
    for status, statutory in STATUTORY_THRESHOLDS.items():
        scale = thresholds.children[status]
        for bracket, amount in zip(scale.brackets, statutory.values()):
            for year, factor in factors.items():
                assert bracket.amount(f"{year}-01-01") == pytest.approx(
                    amount * factor, rel=1e-12
                ), (status, year)
            assert bracket.amount("2040-01-01") == bracket.amount("2030-01-01")


def test_base_mode_keeps_published_values_and_projects_after_them():
    # A published 2026 value for one bracket takes precedence for 2026; 2027
    # still applies its adjustment to the statutory amount, not to the
    # published value. Other brackets are projected from 2026 as usual.
    published = {("joint", 1): {2026: 40_000}}
    _, thresholds = _synthetic_threshold_parameters(
        _rising_then_falling_series(), _rising_then_falling_projections(), published
    )
    joint = thresholds.children["joint"].brackets
    assert joint[0].amount("2026-01-01") == 40_000
    assert joint[0].amount("2027-01-01") == pytest.approx(36_789 * 1.2, rel=1e-12)
    assert joint[1].amount("2026-01-01") == pytest.approx(46_350 * 1.1, rel=1e-12)


# Oregon Kids' Credit: the refactor moved its window average into the shared
# helper. test_or_ctc_sunset.py pins the 2026 dollar amounts, but those floor
# to $50 steps and cannot detect a small window change, so pin the adjustment.

# ORS 315.273(5)(c) base: BLS CUUR0000SA0 for the second quarter of 2022,
# retrieved November 5, 2026 (sum 877.716, average 292.572).
CPI_U_2022_Q2 = (
    ("2022-04-01", "289.109"),
    ("2022-05-01", "292.296"),
    ("2022-06-01", "296.311"),
)


def test_or_ctc_2026_cola_uses_the_window_ending_august_2025():
    for month, value in CPI_U_2022_Q2:
        assert CPI_U(month) == float(value), month
    base = sum(Fraction(value) for _, value in CPI_U_2022_Q2) / 3
    assert base == Fraction("292.572")
    window = _twelve_month_sum(CPI_U_SEPTEMBER_2024_TO_AUGUST_2025) / 12
    # 319.205 / 292.572 - 1 = 9.1031%.
    expected = window / base - 1
    assert float(expected) == pytest.approx(0.0910305839, abs=1e-10)
    assert get_or_ctc_cola(system.parameters, 2026) == pytest.approx(
        float(expected), rel=1e-12
    )
