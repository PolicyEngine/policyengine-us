"""Unified script to extend all uprating factors through 2100."""

import bisect
import datetime
import math
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Dict, Mapping, Optional, Tuple

from policyengine_us.model_api import *
from policyengine_core.periods import Instant, instant


LONG_RUN_CBO_INCOME_BY_SOURCE_PARAMETERS = (
    "adjusted_gross_income",
    "employment_income",
    "taxable_interest_and_ordinary_dividends",
    "qualified_dividend_income",
    "net_capital_gain",
    "self_employment_income",
    "taxable_pension_income",
    "taxable_social_security",
    "irs_other_income",
    "above_the_line_deductions",
)

# Long-range annual growth rates from the 2026 Medicare Trustees Report
# (transmitted 2026-06-09, sha256
# ffa56b9137006872300b0346149eae1613d09a172b6ba118aad48e66dfc48fa8), as
# {year: rate} knots for extend_parameter_values(long_range_growth=...). The
# Trustees set the growth rates for years 11 through 25 of their projection
# (2036-2050) by interpolating between the rate at the end of the short-range
# period and the rate at the start of the last 50 years (file pages 24 and
# 180), and the long-range rates then decline gradually from 2050 to 2100
# (file pages 23 and 173). They publish only the 2050 and 2100 rates, so the
# glide runs in a straight line between those two knots. The Trustees' own
# path bends, as their income-technology elasticity declines at a slowing
# pace and their price elasticity follows a non-linear path between 2050 and
# 2100 (file page 175). Each series also starts its glide at its own last
# projected year, which for CMS's 2034 projections comes a year before the
# Trustees' 2035 start, from the growth rate measured over a pair of its
# projected years. MappingProxyType keeps importers from changing the knots.
#
# Per capita overall health spending grows at GDP plus 0.7 percent (4.3
# percent) in 2050, declining gradually to GDP plus 0.4 percent (4.1 percent)
# by 2100 (file page 173). The Trustees publish no long-range rate for
# out-of-pocket spending or private insurance (Table V.B5, file page 200,
# stops private health insurance in 2035), so this rate serves those series:
# the factors model behind it holds insurance coverage unchanged (file page
# 175), and the Trustees expect "the drivers of health spending will be
# similar for the overall health sector and for the Medicare program" over
# the long range (file page 176). The Trustees extend CMS's national health
# expenditure projections past 2033 by the same long-range methods (Table
# V.B5, note 1, file page 200).
HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH = MappingProxyType(
    {2050: 0.043, 2100: 0.041}
)

# Long-range annual excess of per capita health spending growth over per capita
# GDP growth from the 2026 Medicare Trustees Report (file page 173): per capita
# overall health spending grows at GDP plus 0.7 percentage points (4.3%) in
# 2050 and GDP plus 0.4 percentage points (4.1%) in 2100, implying per capita
# GDP growth of 3.6% in 2050 and 3.7% in 2100. Because 26 U.S.C.
# 36B(b)(3)(A)(ii) and Rev. Proc. 2014-37 sections 3-4 compound the
# multiplicative quotient of premium growth over income growth, store the
# exact rational ratio growth rates (1 + health) / (1 + gdp) - 1 so the glide
# preserves exact half-up rounding without intermediate float truncation.
ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH = MappingProxyType(
    {
        2050: (
            1
            + Fraction(
                Decimal(repr(HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH[2050]))
            )
        )
        / (1 + Fraction(Decimal("0.036")))
        - 1,
        2100: (
            1
            + Fraction(
                Decimal(repr(HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH[2100]))
            )
        )
        / (1 + Fraction(Decimal("0.037")))
        - 1,
    }
)

# Medicaid post-PHE continuous-enrollment unwinding disproportionately shed
# lower-cost children and adults in 2024 and 2025, lifting CMS NHE Table 17
# aggregate Medicaid spending per enrollee by +16.6% (2024) and +12.6% (2025).
# Transitions into these years bridge per-enrollee medical-cost growth with
# CMS NHE Table 1 overall per capita National Health Expenditures (+6.1% in
# 2024, +6.5% in 2025) so unwinding composition shifts are not double-counted
# on top of matched state baselines.
MEDICAID_UNWINDING_BRIDGE_YEARS = frozenset({2024, 2025})

# The Trustees' Medicare cost growth rates exclude the effects of the aging of
# the population and of changes in the sex and time-to-death mix of
# enrollees (file page 172, footnote 81). Spending per enrollee includes
# them: Table II.D1 (file page 29) puts the beneficiary demographic mix at
# -0.1 percent a year in 2051-2100 for each of Parts A, B and D.
MEDICARE_LONG_RANGE_DEMOGRAPHIC_MIX = -0.001


def with_medicare_demographic_mix(
    cost_growth: Mapping[int, float],
) -> Mapping[int, float]:
    """Medicare spending per enrollee growth: the Trustees' cost growth rate
    (excluding demographic impacts) compounded with the long-range
    demographic mix."""
    return MappingProxyType(
        {
            year: (1 + rate) * (1 + MEDICARE_LONG_RANGE_DEMOGRAPHIC_MIX) - 1
            for year, rate in cost_growth.items()
        }
    )


# Parts A, B and D combined: 3.8 percent in 2050, declining to 3.7 percent by
# 2100 (file pages 23 and 180).
MEDICARE_PER_ENROLLEE_LONG_RANGE_GROWTH = with_medicare_demographic_mix(
    {2050: 0.038, 2100: 0.037}
)
# Part B: 3.8 percent in 2050, remaining at 3.8 percent by 2100 (file pages 23
# and 180).
MEDICARE_PART_B_PER_ENROLLEE_LONG_RANGE_GROWTH = with_medicare_demographic_mix(
    {2050: 0.038, 2100: 0.038}
)
# Part D: 4.1 percent in 2050, declining to 3.9 percent by 2100 (file pages 23
# and 179).
MEDICARE_PART_D_PER_ENROLLEE_LONG_RANGE_GROWTH = with_medicare_demographic_mix(
    {2050: 0.041, 2100: 0.039}
)


def get_average_for_12_months_ending_august(
    cpi: Parameter,
    year: int,
    projection: Parameter,
    splice_on_growth: bool = True,
) -> float:
    """Average a monthly price index over the 12 months ending August 31.

    Covers September of ``year - 1`` through August of ``year``: the
    calendar-year index under both 26 U.S.C. 1(f)(4) and (6)(B) and
    ORS 315.273(5).

    The BLS index series hold monthly observations through the latest BLS
    release, then CBO's calendar-year averages at February instants; a
    monthly refresh that reaches a February replaces that instant's
    projection with the observed value. ``projection`` holds CBO's
    projection of this 12-month average, keyed by the tax year it indexes
    (``year + 1``); a calendar-year average would run about four months of
    inflation high.

    Windows with observed months average them, and complete any month
    without an observation with the latest value published before it. Those
    completed months are estimates, not observations, and the model's
    completion policy rather than a statutory or agency rule:

    - a month BLS did not publish inside the observed range takes the prior
      month's value (October 2025, lost to the 2025 lapse in
      appropriations, takes September 2025's);
    - each month after the last observation takes the last observation, so
      the unobserved tail of the latest window is held flat.

    Windows with no observed month splice ``projection`` onto the
    observations by growth. The base is the last window that holds an
    observed month, averaged as above. Each later window multiplies that
    base by the ratio of its own projection to the base window's
    projection, so the index grows from year to year at the rate CBO
    projects, whatever level CBO's vintage gave the base window.
    ``projection`` must hold a value for the tax year the base window
    indexes. With ``splice_on_growth=False`` a window with no observed month
    takes its projection as a level.

    The levels averaged are those in the parameter file, one vintage per
    month. Where BLS revises a series after first publication (the C-CPI-U
    moves from initial to interim to final estimates), that vintage need not
    be the one a statute reads; see ``get_irs_cpi``.
    """
    # February instants can hold annual projections, so only non-February
    # instants identify the end of the observed monthly series (one month
    # conservative when observations end exactly on a February).
    last_observation = max(
        instant(value.instant_str)
        for value in cpi.values_list
        if not value.instant_str.endswith("-02-01")
    )
    window_start = instant(f"{year - 1}-09-01")
    if window_start > last_observation:
        projected = projection(f"{year + 1}-01-01")
        if not splice_on_growth:
            return projected
        # Windows start in September, so the last window with an observed
        # month ends in the August on or after the last observation.
        base_year = last_observation.year + int(last_observation.month >= 9)
        projected_base = projection(f"{base_year + 1}-01-01")
        if projected_base is None:
            raise ValueError(
                f"{projection.name} holds no value for tax year "
                f"{base_year + 1}, which the last window with an observed "
                "month indexes; later windows grow from that value."
            )
        base = get_average_for_12_months_ending_august(cpi, base_year, projection)
        return base * projected / projected_base
    window_months = [
        window_start.offset(month, MONTH) for month in range(MONTHS_IN_YEAR)
    ]
    # A parameter lookup returns the latest value dated on or before the
    # month, which is the completion policy above for a month inside the
    # observed range; capping the month at the last observation extends it
    # to the tail.
    return (
        sum(cpi(min(month, last_observation)) for month in window_months)
        / MONTHS_IN_YEAR
    )


def get_irs_cpi(parameters: ParameterNode, year: int) -> float:
    """The C-CPI-U for a calendar year under 26 U.S.C. 1(f)(6)(B).

    The average over the 12 months ending August 31 of ``year``, which
    indexes tax parameters for ``year + 1``.

    1(f)(6)(A) fixes the vintage: the C-CPI-U values to use are the latest
    ones as of the date BLS publishes the initial August value for ``year``.
    c_cpi_u.yaml holds one vintage per month, whichever was current when the
    month was entered, and BLS revises C-CPI-U values after first
    publication (August 2025 is 179.656 in the file and was 179.839 in the
    BLS data API on 2026-10-06). So for a past year this reconstructs the
    statutory index from the file's vintages, not necessarily from the
    statutory vintage. Amounts the IRS has published are encoded in the
    parameter files and take precedence for their own years; this index
    only extends them.
    """
    cpi = parameters.gov.bls.cpi
    return get_average_for_12_months_ending_august(
        cpi.c_cpi_u, year, cpi.tax_year_projection.c_cpi_u
    )


def get_cpi_u_average_for_12_months_ending_august(
    parameters: ParameterNode, year: int
) -> float:
    """Average the CPI-U series over the 12 months ending August 31."""
    cpi = parameters.gov.bls.cpi
    return get_average_for_12_months_ending_august(
        cpi.cpi_u, year, cpi.tax_year_projection.cpi_u
    )


def get_ar_cpi(parameters: ParameterNode, calendar_year: int) -> float:
    """Average unchained CPI-U for the twelve months ending August 31.

    A.C.A. 26-51-201(d)(2), Act 1459 of 2013, section 2, PDF page 3.
    For calendar year T this includes September T-1 through August T.
    """
    cpi = parameters.gov.bls.cpi.cpi_u
    start = instant(f"{calendar_year - 1}-09-01")
    return (
        sum(cpi(start.offset(month, MONTH)) for month in range(MONTHS_IN_YEAR))
        / MONTHS_IN_YEAR
    )


AR_INCOME_TAX_INDEX = "gov.states.ar.tax.income.uprating"
# PolicyEngine selects 2026 as the first adjustment year under
# us-ar:first-indexed-year-after-act-1-2026. Neither (a)(5) nor (d) names it.
# DFA indexed newly enacted tables in its 2022-2024 cards, but lists unindexed
# bounds in its withholding formula effective January 2026, before the
# adjustment's August 2026 CPI window ends. DFA's 2026 card indexes Act 1's
# tables for 2026 too.
AR_FIRST_INDEXED_YEAR = 2026


def get_ar_cost_of_living_adjustment(parameters: ParameterNode, year: int) -> float:
    """Arkansas's cost-of-living adjustment for calendar (tax) year ``year``.

    A.C.A. 26-51-201(d)(2), as amended by Act 1459 of 2013, section 2: the
    percentage, if any, by which the CPI for the current calendar year
    exceeds the CPI for the preceding one, capped at the uprating cap. Each
    calendar year's CPI is the average for the twelve months ending August
    31 of that year, so tax year Y compares September Y-1 through August Y
    with September Y-2 through August Y-1. DFA's 2018-2021 cards follow this
    window (see test_ar_income_tax_indexing.py).
    """
    increase = get_ar_cpi(parameters, year) / get_ar_cpi(parameters, year - 1) - 1
    cap = parameters.gov.states.ar.tax.income.uprating_cap(f"{year}-01-01")
    return min(cap, max(increase, 0))


def round_ar_income_tax_bound(amount: float, interval: float) -> float:
    """Round to the nearest ``interval``, with an exact half rounded down.

    26-51-201(d)(1) rounds to the nearest $100 and names no rule for an
    exact $50. DFA rounded both observed ties down: the 2022 card's $5,100
    ($5,000 x 1.03 = $5,150) and the 2024 card's $25,700 ($25,000 x 1.03 =
    $25,750). Rounding to 1e-6 units first keeps floating-point error in the
    product from breaking a tie.
    """
    return math.ceil(round(amount / interval - 0.5, 6)) * interval


def extend_ar_income_tax_uprating(parameters: ParameterNode, end_year: int) -> None:
    """Build Arkansas's income tax index and index its bracket bounds.

    The diagnostic index is 1 before AR_FIRST_INDEXED_YEAR and compounds
    each year's unrounded cost-of-living adjustment from then on. Bound
    metadata identifies the parameters this extension adjusts; the bounds
    do not multiply their statutory bases by that cumulative index.

    Each bound whose uprating metadata names this index is then set, for
    every year from AR_FIRST_INDEXED_YEAR to ``end_year``, by adjusting the
    preceding rounded bound and rounding again to its metadata's interval.
    The first adjustment starts from the 2026 statutory value. Core's own
    rounding would send exact ties to even, so the bounds are written here,
    and Core's uprating, which starts after a parameter's last value, then
    adds nothing. Bracket-adjustment amounts are not bounds and stay fixed.
    Call this once, on a freshly loaded tree: it reads each bound's 2026
    value as the statutory base.
    """
    income = parameters.gov.states.ar.tax.income
    index = income.uprating
    for year in range(AR_FIRST_INDEXED_YEAR, end_year + 1):
        increase = get_ar_cost_of_living_adjustment(parameters, year)
        index.update(
            period=f"year:{year}-01-01:1",
            value=index(f"{year - 1}-01-01") * (1 + increase),
        )
    index.update(start=instant(f"{end_year}-01-01"), value=index(f"{end_year}-01-01"))

    base_instant = f"{AR_FIRST_INDEXED_YEAR}-01-01"
    for parameter in income.rates.main.get_descendants():
        if not isinstance(parameter, Parameter):
            continue
        meta = parameter.metadata.get("uprating")
        if not isinstance(meta, dict) or meta.get("parameter") != AR_INCOME_TAX_INDEX:
            continue
        interval = meta["rounding"]["interval"]
        base = parameter(base_instant)
        starts_at_base = parameter.values_list[-1].instant_str >= base_instant
        bound = base
        for year in range(AR_FIRST_INDEXED_YEAR, end_year + 1):
            bound = round_ar_income_tax_bound(
                bound * (1 + get_ar_cost_of_living_adjustment(parameters, year)),
                interval,
            )
            parameter.update(
                start=instant(f"{year}-01-01"),
                value=bound,
            )
        if starts_at_base:
            # Backdating copies a parameter's earliest value to earlier
            # years; keep that the statutory value, not the indexed one.
            parameter.update(
                period=f"year:{AR_FIRST_INDEXED_YEAR - 1}-01-01:1", value=base
            )


def get_or_ctc_cpi_base(parameters: ParameterNode) -> float:
    """ORS 315.273(5)(c): the monthly averaged CPI-U for the second quarter of
    calendar year 2022, the base of the Oregon Kids' Credit adjustment."""
    cpi = parameters.gov.bls.cpi.cpi_u
    return sum(cpi(f"2022-{month:02d}-01") for month in (4, 5, 6)) / 3


def get_or_ctc_cola(parameters: ParameterNode, tax_year: int) -> float:
    """Calculate the Oregon Kids' Credit cost-of-living adjustment.

    ORS 315.273(5)(b)-(c): the percentage (if any) by which the monthly
    averaged unchained U.S. City Average CPI-U for the 12 consecutive months
    ending August 31 of the prior calendar year exceeds the monthly averaged
    index for the second quarter of calendar year 2022.
    """
    window = get_cpi_u_average_for_12_months_ending_august(parameters, tax_year - 1)
    return max(window / get_or_ctc_cpi_base(parameters) - 1, 0)


def get_irs_cola_denominator(parameters: ParameterNode, base_year: int) -> float:
    """Denominator of the 26 U.S.C. 1(f)(3) cost-of-living adjustment.

    For a provision that substitutes a base year no later than 2016 for
    "calendar year 2016" in 1(f)(3)(A)(ii): the (unchained) CPI for the base
    year multiplied by the 1(f)(3)(B) amount, the C-CPI-U for calendar year
    2016 divided by the CPI for calendar year 2016. The unchained CPI-U
    carries pre-2017 base years onto the chained index.
    """
    if base_year > 2016:
        raise ValueError(
            "1(f)(3)(C) replaces this denominator with the C-CPI-U for base "
            f"years after 2016; got {base_year}."
        )
    cpi = parameters.gov.bls.cpi
    cpi_2016, cpi_base_year = (
        get_average_for_12_months_ending_august(
            cpi.cpi_u, year, cpi.tax_year_projection.cpi_u
        )
        for year in (2016, base_year)
    )
    return cpi_base_year * get_irs_cpi(parameters, 2016) / cpi_2016


def get_irs_cola(
    parameters: ParameterNode,
    tax_year: int,
    base_year: int,
) -> float:
    """Calculate a 26 U.S.C. 1(f)(3) cost-of-living adjustment.

    The percentage (if any) by which the C-CPI-U for the calendar year
    preceding ``tax_year`` exceeds the denominator for ``base_year``; see
    ``get_irs_cola_denominator``.
    """
    chained = get_irs_cpi(parameters, tax_year - 1)
    return max(chained / get_irs_cola_denominator(parameters, base_year) - 1, 0)


def get_average_for_12_months_ending_march(cpi: Parameter, year: int) -> float:
    """Average a monthly price index over the 12 months ending March 31.

    Covers April of ``year - 1`` through March of ``year``: the calendar-year
    index for the HSA amounts, which 26 U.S.C. 223(g)(1) obtains by applying
    1(f)(4) "by substituting 'March 31' for 'August 31'". Observed months
    are read as published; unobserved months are interpolated toward the
    index's calendar-year projection points by
    ``get_projected_cpi_u_for_month``, so a window that straddles the last
    observation is neither held flat nor read from a point centred months
    away from it.
    """
    end = instant(f"{year}-03-01")
    return (
        sum(
            get_projected_cpi_u_for_month(cpi, end.offset(-month, MONTH))
            for month in range(MONTHS_IN_YEAR)
        )
        / MONTHS_IN_YEAR
    )


# The base year 223(g)(1)(B)(i) substitutes for calendar year 2016.
HSA_CONTRIBUTION_LIMIT_BASE_YEAR = 1997


def get_hsa_cola_denominator(parameters: ParameterNode) -> float:
    """Denominator of the 26 U.S.C. 223(g)(1) cost-of-living adjustment.

    Multiply the 1997 CPI by the 1(f)(3)(B) ratio of the 2016 C-CPI-U to the
    2016 CPI. Section 223(g)(1) substitutes March 31 in 1(f)(4), so both
    ordinary CPI windows end in March. Section 1(f)(6)(B) separately sets
    an August window for C-CPI-U. Section 223(g)(1)'s June 1 deadline
    supports using the March window for the recurring prior-year C-CPI-U.
    The fixed August 2016 data were already available when chained indexing
    took effect. For that conversion, the model uses the same March window
    for both 2016 series to compare their levels over the same months.

    Section 1(f)(6)(A) separately sets the vintage as of the initial August
    release. That preceding-year release comes after the HSA deadline. The
    model uses the vintages in its input series and interpolates forecasts
    for missing future months. See ``get_hsa_cola`` for the historical fit.
    """
    cpi = parameters.gov.bls.cpi
    ratio_2016 = get_average_for_12_months_ending_march(
        cpi.c_cpi_u, 2016
    ) / get_average_for_12_months_ending_march(cpi.cpi_u, 2016)
    return (
        get_average_for_12_months_ending_march(
            cpi.cpi_u, HSA_CONTRIBUTION_LIMIT_BASE_YEAR
        )
        * ratio_2016
    )


def get_hsa_cola(
    parameters: ParameterNode,
    tax_year: int,
    denominator: Optional[float] = None,
) -> float:
    """The 26 U.S.C. 223(g)(1) cost-of-living adjustment for ``tax_year``.

    The 1(f)(3) adjustment with calendar year 1997 in place of 2016, and with
    1(f)(4) applied by substituting March 31 for August 31: the percentage
    (if any) by which the C-CPI-U for the calendar year before ``tax_year``,
    averaged over the 12 months ending March 31, exceeds
    ``get_hsa_cola_denominator``. The March recipe fits 15 of the 18 limits
    the IRS published for 2019 through 2027. The 2019 and 2023 family limits
    and the 2025 self-only limit come out $50 lower. An August window for
    both 2016 series fits all 18. Both recipes reconstruct Rev. Proc.
    2018-18's revised 2018 limits, including $6,850 for family coverage,
    using the BLS data in ``gov.bls.cpi``. The model encodes the originally
    published $6,900 family amount as permitted by Rev. Proc. 2018-27.
    The model uses published amounts for published years. ``denominator``
    lets a caller computing many years pass it once.
    """
    if denominator is None:
        denominator = get_hsa_cola_denominator(parameters)
    chained = get_average_for_12_months_ending_march(
        parameters.gov.bls.cpi.c_cpi_u, tax_year - 1
    )
    return max(chained / denominator - 1, 0)


def get_nyc_income_tax_elimination_credit_cola(
    parameters: ParameterNode, tax_year: int
) -> float:
    """Calculate the NYC income tax elimination credit cost-of-living adjustment.

    Tax Law § 1310(h)(1)(B)(iii): the percentage by which the consumer price
    index for the calendar year preceding the tax year exceeds the consumer
    price index for calendar year 2024. Section 1310(h)(3)(A) defines a
    calendar year's index as the average CPI-U for all urban consumers for
    the 12 months ending August 31 of that year.
    """
    CPI_BASE_YEAR = 2024
    base = get_cpi_u_average_for_12_months_ending_august(parameters, CPI_BASE_YEAR)
    window = get_cpi_u_average_for_12_months_ending_august(parameters, tax_year - 1)
    return max(window / base - 1, 0)


# Indices for base-mode uprating. Statutes that index a stated dollar amount
# from a base year give each tax year that amount plus its increase, the
# amount times the cost-of-living adjustment, rounded. Core's base mode
# (``metadata.uprating.base``) computes exactly that from an index:
#
#     value(Y) = base + round(base * (index(Y) / index(base.period) - 1))
#
# with ``base.floor`` holding the ratio at 1, for statutes that add "the
# percentage (if any) by which" the index exceeds its base-year level. Each
# index below holds, at tax year Y, the statute's index for the calendar year
# before Y, so a statute's base year B is ``base.period: B + 1``. The values
# run through ``end_year`` and hold from there.


def _set_annual_index(index: Parameter, values: Dict[int, float], end_year: int):
    for year, value in values.items():
        index.update(period=f"year:{year}-01-01:1", value=value)
    index.update(start=instant(f"{end_year}-01-01"), value=values[end_year])


def _first_index_year(index: Parameter) -> int:
    """The first tax year an index covers: its YAML placeholder's year."""
    return int(min(value.instant_str for value in index.values_list)[:4])


def set_irs_c_cpi_u_index(parameters: ParameterNode, end_year: int) -> None:
    """Fill ``gov.irs.indexing.c_cpi_u``, the 26 U.S.C. 1(f)(3) index.

    For tax year Y, the index for calendar year Y - 1: from 2016, the C-CPI-U
    averaged over the 12 months ending August 31 (1(f)(6)(B)); before 2016,
    ``get_irs_cola_denominator``'s value for that year, the CPI-U over the
    same months times the 1(f)(3)(B) ratio for 2016. So for a provision that
    substitutes base year B (2016 or earlier) for 2016 in 1(f)(3)(A)(ii),
    index(Y) / index(B + 1) - 1 is ``get_irs_cola(parameters, Y, B)`` before
    its floor at zero, which ``base.floor`` applies. Before 2018 the IRS
    indexed by the CPI-U, and the ratio of two pre-2017 values is the CPI-U
    ratio it used.
    """
    index = parameters.gov.irs.indexing.c_cpi_u
    values = {}
    for year in range(_first_index_year(index), end_year + 1):
        calendar_year = year - 1
        if calendar_year >= 2016:
            values[year] = get_irs_cpi(parameters, calendar_year)
        else:
            values[year] = get_irs_cola_denominator(parameters, calendar_year)
    _set_annual_index(index, values, end_year)


def set_hsa_c_cpi_u_index(parameters: ParameterNode, end_year: int) -> None:
    """Fill ``gov.irs.indexing.hsa_c_cpi_u``, the 26 U.S.C. 223(g)(1) index.

    For tax year Y, the index for calendar year Y - 1, averaged over the 12
    months ending March 31, as 223(g)(1) applies 1(f)(4): for the 1997 base
    year, ``get_hsa_cola_denominator``; from calendar year 2017, the C-CPI-U;
    for calendar years 1998 to 2016, when 223(g) indexed by the CPI-U, the
    CPI-U scaled to the denominator. So index(Y) / index(1998) - 1 is
    ``get_hsa_cola(parameters, Y)`` before its floor at zero from 2018, and
    the CPI-U adjustment before.
    """
    index = parameters.gov.irs.indexing.hsa_c_cpi_u
    cpi = parameters.gov.bls.cpi
    denominator = get_hsa_cola_denominator(parameters)
    cpi_u_base_year = get_average_for_12_months_ending_march(
        cpi.cpi_u, HSA_CONTRIBUTION_LIMIT_BASE_YEAR
    )
    values = {}
    for year in range(_first_index_year(index), end_year + 1):
        calendar_year = year - 1
        if calendar_year == HSA_CONTRIBUTION_LIMIT_BASE_YEAR:
            values[year] = denominator
        elif calendar_year >= 2017:
            values[year] = get_average_for_12_months_ending_march(
                cpi.c_cpi_u, calendar_year
            )
        else:
            values[year] = (
                get_average_for_12_months_ending_march(cpi.cpi_u, calendar_year)
                * denominator
                / cpi_u_base_year
            )
    _set_annual_index(index, values, end_year)


def set_medical_care_c_cpi_u_index(parameters: ParameterNode, end_year: int) -> None:
    """Build the medical index for projecting long-term care premium limits.

    26 U.S.C. 213(d)(10)(B)(ii) compares the medical care component of the
    C-CPI-U for August of the year before the tax year with that component of
    the CPI for August 1996, "multiplied by the amount determined under
    section 1(f)(3)(B)". That default conversion uses the all-items indexes
    averaged over the 12 months ending August 2016. The Secretary, in
    consultation with the Secretary of Health and Human Services, must
    prescribe an adjustment the Secretary determines more appropriate. The
    available sources do not identify a prescribed replacement method.

    The model retains the stated annual IRS limits. For unpublished
    limits, it chooses the medical components' August-2016 ratio as a
    splice convention, joining their levels at that overlap. Each 1997
    amount plus its increase rounded to the nearest $10 then gives all five
    2027 limits in Rev. Proc. 2026-35, section 3.29. This consistency does
    not identify the agency's exact method.
    Earlier published limits depart from this formula (see
    ``tests/core/test_base_mode_uprating.py``).

    For tax year Y, the index takes August of Y - 1 and scales CPI-U medical
    values through August 2016 by that ratio. From August 2017, it reads
    C-CPI-U medical values through the last published August. After that,
    it grows the last observed level with CBO's calendar-year CPI-U medical
    care growth (``gov.bls.cpi.cpi_u_medical_care``). That annual unchained
    growth proxies future chained August growth.
    """
    index = parameters.gov.irs.indexing.medical_care_c_cpi_u
    cpi = parameters.gov.bls.cpi
    unchained = cpi.cpi_u_medical_care_nsa_august
    chained = cpi.c_cpi_u_medical_care_august
    ratio_2016 = chained("2016-08-01") / unchained("2016-08-01")
    last_august = max(int(value.instant_str[:4]) for value in chained.values_list)
    last_chained = chained(f"{last_august}-08-01")
    projection = cpi.cpi_u_medical_care
    values = {}
    for year in range(_first_index_year(index), end_year + 1):
        august = year - 1
        if august <= 2016:
            values[year] = unchained(f"{august}-08-01") * ratio_2016
        elif august <= last_august:
            values[year] = chained(f"{august}-08-01")
        else:
            values[year] = (
                last_chained
                * projection(f"{august}-01-01")
                / projection(f"{last_august}-01-01")
            )
    _set_annual_index(index, values, end_year)


def set_or_ctc_cpi(parameters: ParameterNode, end_year: int) -> None:
    """Fill the Oregon Kids' Credit index, ORS 315.273(5).

    For the 2023 base year, ``get_or_ctc_cpi_base``, the second-quarter 2022
    CPI-U; for each later tax year Y, the CPI-U averaged over the 12 months
    ending August 31 of Y - 1. So index(Y) / index(2023) - 1 is
    ``get_or_ctc_cola(parameters, Y)`` before its floor at zero.
    """
    index = parameters.gov.states.children["or"].tax.income.credits.ctc.cpi
    first_year = _first_index_year(index)
    values = {first_year: get_or_ctc_cpi_base(parameters)}
    for year in range(first_year + 1, end_year + 1):
        values[year] = get_cpi_u_average_for_12_months_ending_august(
            parameters, year - 1
        )
    _set_annual_index(index, values, end_year)


def set_nyc_income_tax_elimination_credit_cpi(
    parameters: ParameterNode, end_year: int
) -> None:
    """Fill the NYC income tax elimination credit index, Tax Law § 1310(h).

    For tax year Y, the CPI-U averaged over the 12 months ending August 31 of
    Y - 1 (§ 1310(h)(3)(A)); the 2025 value, the base for the statutory
    amounts, is the 2024 index. So index(Y) / index(2025) - 1 is
    ``get_nyc_income_tax_elimination_credit_cola(parameters, Y)`` before its
    floor at zero.
    """
    index = parameters.gov.local.ny.nyc.tax.income.credits.income_tax_elimination.cpi
    values = {
        year: get_cpi_u_average_for_12_months_ending_august(parameters, year - 1)
        for year in range(_first_index_year(index), end_year + 1)
    }
    _set_annual_index(index, values, end_year)


def set_ut_taxpayer_credit_cpi(parameters: ParameterNode, end_year: int) -> None:
    """Fill the Utah taxpayer credit index, Utah Code 59-10-1018(5) and (6).

    For tax year Y, the CPI for calendar year Y - 1, which (5)(d) and (6)(c)
    take from 26 U.S.C. 1(f)(4) and (5): the unchained CPI-U averaged over the
    12 months ending August 31 of Y - 1, not the C-CPI-U of 1(f)(6). The 2021
    value, the base for the statutory amounts, is the calendar year 2020
    index. So index(Y) / index(2021) is one plus the percentage change that
    (5)(a) and (6)(a) apply to the $15,095, $22,643 and $1,750 amounts.
    """
    index = parameters.gov.states.ut.tax.income.credits.taxpayer.cpi
    values = {
        year: get_cpi_u_average_for_12_months_ending_august(parameters, year - 1)
        for year in range(_first_index_year(index), end_year + 1)
    }
    _set_annual_index(index, values, end_year)


def set_mt_tuition_subtraction_cpi(parameters: ParameterNode, end_year: int) -> None:
    """Fill the Montana tuition subtraction index, MCA 15-30-2120(11).

    For tax year Y, the CPI-U (MCA 15-30-2101(1)) for June of Y - 1; the 2025
    value, the base for the statutory amounts, is the June 2024 index. So
    index(Y) / index(2025) is the inflation factor that (11) applies to the
    15-30-2120(5)(a) caps. An unobserved June is interpolated toward CBO's
    projections (``get_projected_cpi_u_for_month``).
    """
    index = parameters.gov.states.mt.tax.income.subtractions.tuition.cpi
    cpi_u = parameters.gov.bls.cpi.cpi_u
    values = {
        year: get_projected_cpi_u_for_month(cpi_u, instant(f"{year - 1}-06-01"))
        for year in range(_first_index_year(index), end_year + 1)
    }
    _set_annual_index(index, values, end_year)


def set_ny_itemized_phase_out_cpi(parameters: ParameterNode, end_year: int) -> None:
    """Fill the pre-TCJA 26 U.S.C. § 68(b)(2) index retained by NY Tax Law § 615(a).

    Tax year Y uses the CPI-U for the 12 months ending August 31 of Y - 1.
    The 2013 index holds the corresponding calendar year 2012 base.
    """
    index = parameters.gov.states.ny.tax.income.deductions.itemized.phase_out.cpi
    values = {
        year: get_cpi_u_average_for_12_months_ending_august(parameters, year - 1)
        for year in range(_first_index_year(index), end_year + 1)
    }
    _set_annual_index(index, values, end_year)


def get_projected_cpi_u_for_month(cpi: Parameter, month: Instant) -> float:
    """CPI-U for a month, interpolated toward CBO's projections if unobserved.

    The model's CPI-U series holds BLS monthly observations, then CBO's
    calendar-year averages as projection points at February instants (see
    ``get_average_for_12_months_ending_august`` and #9608; the comments in
    cpi_u.yaml name each point's calendar year). A calendar-year average
    sits halfway between June and July of its year. So an unobserved month
    is interpolated geometrically, by month, between the last observation
    and the next projection point placed there, or between two such points;
    past the last point the index holds flat.

    As in ``get_average_for_12_months_ending_august``, only non-February
    instants identify the end of the observed series, and no branch reads
    an instant a refresh could have turned from projection into
    observation: a February in the last observation's year is never an
    anchor. That only matters when observations end in January (any later
    month already follows that February): the February may then hold that
    year's projection or an observation, so it is skipped, and the months
    after January interpolate toward the next year's point.
    """
    last_observation = max(
        instant(value.instant_str)
        for value in cpi.values_list
        if not value.instant_str.endswith("-02-01")
    )
    if month <= last_observation:
        return cpi(month)

    def month_index(date: Instant) -> float:
        return 12 * date.year + date.month - 1

    anchors = [(month_index(last_observation), cpi(last_observation))] + sorted(
        (12 * int(value.instant_str[:4]) + 5.5, value.value)
        for value in cpi.values_list
        if value.instant_str.endswith("-02-01")
        and int(value.instant_str[:4]) > last_observation.year
    )
    target = month_index(month)
    for (start, start_level), (end, end_level) in zip(anchors, anchors[1:]):
        if target <= end:
            share = (target - start) / (end - start)
            return start_level * (end_level / start_level) ** share
    return anchors[-1][1]


def extend_nsa_cpi_u_projections(parameters: ParameterNode) -> None:
    """Append calendar-year CPI-U forecast points to the independent NSA series.

    BLS CUUR0000SA0 observations take precedence. After the last observation,
    use the existing CBO calendar-year CPI-U forecast and monthly interpolation
    policy as a proxy for future NSA months; CBO does not forecast individual
    August observations. These appended February points are forecasts, not BLS
    observations. Vermont uses the separate CBO tax-year averages instead.
    """
    cpi = parameters.gov.bls.cpi
    nsa = cpi.cpi_u_nsa
    last_observation = max(instant(value.instant_str) for value in nsa.values_list)
    for value in sorted(cpi.cpi_u.values_list, key=lambda value: value.instant_str):
        date = instant(value.instant_str)
        if date > last_observation and value.instant_str.endswith("-02-01"):
            nsa.update(start=date, value=value.value)


def extend_ri_property_tax_relief(parameters: ParameterNode, end_year: int) -> None:
    """Apply R.I. Gen. Laws § 44-33-9(1)–(2) starting from the 2022 amounts."""
    relief = parameters.gov.states.ri.tax.income.credits.property_tax
    cpi = parameters.gov.bls.cpi.cpi_u
    # Core's interior thresholds start at the next whole dollar after the
    # statutory inclusive endpoints. The last threshold is the income ceiling.
    amounts = [(relief.max_amount, 0)]
    for scale in (relief.rate.one_person, relief.rate.multiple_people):
        amounts.extend((bracket.threshold, 1) for bracket in scale.brackets[1:-1])
        amounts.append((scale.brackets[-1].threshold, 0))

    prior_date = instant("2022-01-01")
    prior_cpi = Decimal(str(get_projected_cpi_u_for_month(cpi, instant("2021-09-01"))))
    for year in range(2023, end_year + 1):
        date = instant(f"{year}-01-01")
        september = instant(f"{year - 1}-09-01")
        current_cpi = Decimal(str(get_projected_cpi_u_for_month(cpi, september)))
        # BLS publishes the September 12-month change to one decimal place.
        change = (100 * (current_cpi / prior_cpi - 1)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        multiplier = 1 + max(change, Decimal(0)) / 100
        for parameter, offset in amounts:
            prior_amount = Decimal(str(parameter(prior_date))) - offset
            rounded = (prior_amount * multiplier / 5).to_integral_value(
                rounding=ROUND_CEILING
            ) * 5
            parameter.update(start=date, value=int(rounded) + offset)
        prior_date = date
        prior_cpi = current_cpi


def extend_mi_homestead_credit(parameters: ParameterNode, end_year: int) -> None:
    """Project the thresholds in MCL 206.520(1), (8), and (15)."""
    credit = parameters.gov.states.mi.tax.income.credits.homestead_property_tax
    # The index holds the preceding calendar year's average CPI-U at each
    # tax year. Apply its annual change to the prior year's rounded amount.
    cpi = parameters.gov.hhs.fpg_uprating
    for parameter in (credit.property_value_limit, credit.reduction.start, credit.cap):
        last_year = int(parameter.values_list[0].instant_str[:4])
        amount = Decimal(str(parameter(f"{last_year}-01-01")))
        for year in range(last_year + 1, end_year + 1):
            date = f"{year}-01-01"
            prior_cpi = Decimal(str(cpi(f"{year - 1}-01-01")))
            adjusted = amount * Decimal(str(cpi(date))) / prior_cpi
            amount = 100 * (adjusted / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            parameter.update(start=instant(date), value=int(amount))

    # MCL 211.27a(2)(a) caps annual growth at 5%. Use CPI-U as a proxy
    # after the last published State Tax Commission multiplier.
    index = credit.taxable_value_index
    last_year = int(index.values_list[0].instant_str[:4])
    for year in range(last_year + 1, end_year + 1):
        date = f"{year}-01-01"
        prior = f"{year - 1}-01-01"
        multiplier = min(1.05, cpi(date) / cpi(prior))
        index.update(start=instant(date), value=index(prior) * multiplier)

    # Table B's resource limit is the upper end of the last band with a
    # positive credit under the phase-out in MCL 206.520(8).
    limit = credit.household_resources_limit
    last_year = int(limit.values_list[0].instant_str[:4])
    for year in range(last_year + 1, end_year + 1):
        date = f"{year}-01-01"
        rate = Decimal(str(credit.reduction.rate(date)))
        last_positive_step = math.ceil(1 / rate) - 1
        value = credit.reduction.start(
            date
        ) + last_positive_step * credit.reduction.increment(date)
        limit.update(start=instant(date), value=value)


def get_vt_cpi(parameters: ParameterNode, tax_year: int) -> float:
    """Vermont's unchained NSA CPI-U average under 32 V.S.A. 5811 and 5822.

    A window with no observed month takes CBO's projected level of the
    national CPI-U average for that window.
    """
    cpi = parameters.gov.bls.cpi
    return get_average_for_12_months_ending_august(
        cpi.cpi_u_nsa,
        tax_year - 1,
        cpi.tax_year_projection.cpi_u,
        splice_on_growth=False,
    )


def extend_vt_cpi_u_indexed_amounts(parameters: ParameterNode, end_year: int) -> None:
    """Extend Vermont amounts from statutory bases, preserving published anchors.

    32 V.S.A. 5811(21)(C)-(D) and 5822(a)-(b) substitute unchained CPI-U
    in the federal September-August window. The 2017 base window is inferred
    from agency amounts, not expressly specified in the statute. That window
    and rounding reproduce published 2021-2025 deductions and 2024-2026
    brackets. Earlier agency rounding differs in some years, so historical
    anchors are retained.
    The 2026 bracket anchors are explicitly labelled preliminary in the YAML;
    2026 deductions and exemptions are calculated estimates pending publication.
    """
    tax = parameters.gov.states.vt.tax.income
    standard = tax.deductions.standard
    amounts = [(standard.additional, 1_000, 50), (tax.exemption.personal, 4_150, 50)]
    for status, base in (
        ("SINGLE", 6_000),
        ("SEPARATE", 6_000),
        ("HEAD_OF_HOUSEHOLD", 9_000),
        ("JOINT", 12_000),
        ("SURVIVING_SPOUSE", 12_000),
    ):
        amounts.append((standard.base.children[status], base, 50))
    for status, bases in (
        ("single", (38_700, 93_700, 195_450)),
        ("head_of_household", (51_850, 133_850, 216_700)),
        ("joint", (64_600, 156_150, 237_950)),
        ("surviving_spouse", (64_600, 156_150, 237_950)),
        ("separate", (32_300, 78_075, 118_975)),
    ):
        scale = getattr(tax.rates, status)
        for bracket, base in zip(scale.brackets[1:], bases):
            amounts.append(
                (bracket.threshold, base, 25 if status == "separate" else 50)
            )
    denominator = get_vt_cpi(parameters, 2018)
    for parameter, base, interval in amounts:
        first_year = 1 + max(
            int(value.instant_str[:4]) for value in parameter.values_list
        )
        for year in range(first_year, end_year + 1):
            cola = max(get_vt_cpi(parameters, year) / denominator - 1, 0)
            value = base + math.floor(base * cola / interval) * interval
            parameter.update(start=instant(f"{year}-01-01"), value=float(value))


def round_wi_amount(amount: float) -> float:
    """Wis. Stat. 71.05(22)(dt), 71.06(2e)(c): nearest $10, $5 ties upward."""
    return float(
        (Decimal(str(amount)) / 10).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 10
    )


def get_wi_august_cpi(parameters: ParameterNode, tax_year: int) -> float:
    """Prior-August NSA CPI-U; unobserved August levels are forecast proxies."""
    return get_projected_cpi_u_for_month(
        parameters.gov.bls.cpi.cpi_u_nsa, instant(f"{tax_year - 1}-08-01")
    )


def extend_wi_cpi_u_indexed_amounts(parameters: ParameterNode, end_year: int) -> None:
    """Apply Wisconsin's statutory bases, August index, rounding and no decrease.

    71.05(22)(dp)-(dt) uses August 1999 for single/head amounts and August
    2015 for joint/separate amounts. 71.06(2e)(bm) indexes the Act 15 bracket
    bases against August 2024. Only years beyond each published anchor are
    generated. The dependent limitation in 71.05(22)(f) uses federal indexing
    and is outside this helper.
    """
    tax = parameters.gov.states.wi.tax.income
    for parameter in tax.get_descendants():
        if not isinstance(parameter, Parameter):
            continue
        rule = parameter.metadata.get("wisconsin_indexing")
        if not rule or "base" not in rule:
            continue
        first_year = 1 + max(
            int(value.instant_str[:4]) for value in parameter.values_list
        )
        base_index = parameters.gov.bls.cpi.cpi_u_nsa(f"{rule['base_year']}-08-01")
        for year in range(first_year, end_year + 1):
            unrounded = (
                Decimal(str(rule["base"]))
                * Decimal(str(get_wi_august_cpi(parameters, year)))
                / Decimal(str(base_index))
            )
            value = max(parameter(f"{year - 1}-01-01"), round_wi_amount(unrounded))
            parameter.update(start=instant(f"{year}-01-01"), value=value)

    standard = tax.deductions.standard
    crossover = standard.phase_out.head_of_household.brackets[2].threshold
    first_year = 1 + max(int(value.instant_str[:4]) for value in crossover.values_list)
    for year in range(first_year, end_year + 1):
        date = f"{year}-01-01"
        difference = standard.max.HEAD_OF_HOUSEHOLD(date) - standard.max.SINGLE(date)
        rate_difference = standard.phase_out.head_of_household.brackets[1].rate(
            date
        ) - standard.phase_out.single.brackets[1].rate(date)
        value = (
            standard.phase_out.single.brackets[1].threshold(date)
            + difference / rate_difference
        )
        crossover.update(start=instant(date), value=float(math.floor(value + 0.5)))


def get_la_cpi_u_percentage_increase(cpi: ParameterNode, year: int) -> float:
    """The CPI-U percentage increase for calendar ``year``, as BLS reports it.

    La. R.S. 47:294(B) and 47:44.1(A) multiply the prior year's amount by
    "the percentage increase in the Consumer Price Index ... (CPI-U), as
    reported by the United States Department of Labor, Bureau of Labor
    Statistics ... for the previous calendar year". For tax year 2026, LDR
    Revenue Information Bulletin 26-019 applied 2.7%. The bulletin names no
    comparison months, but 2.7% is the December 2024 to December 2025 change
    as BLS reported it (324.054 / 315.605, not seasonally adjusted: 2.677%).
    The 2025 annual-average change (321.943 / 313.689) was 2.6%, and the
    unrounded 2.677% would give $12,835 rather than the bulletin's $12,838.
    So the percentage is the December-over-December change rounded to one
    decimal place, as BLS reports it. A fall in the index is not an
    increase, so the percentage is never negative.

    ``cpi`` is the ``gov.bls.cpi`` node. BLS reports the change from the not
    seasonally adjusted index, so the published Decembers in
    ``cpi_u_nsa_december`` are used when both years have one. Otherwise
    both Decembers come from the model's not seasonally adjusted CPI-U
    series through ``get_projected_cpi_u_for_month``. CBO supplies annual
    averages for projected months, so those months have no seasonal pattern.
    """
    december = cpi.cpi_u_nsa_december
    published = {int(value.instant_str[:4]) for value in december.values_list}
    if {year - 1, year} <= published:
        current = december(f"{year}-12-01")
        prior = december(f"{year - 1}-12-01")
    else:
        current = get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year}-12-01"))
        prior = get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year - 1}-12-01"))
    change = 100 * (Decimal(repr(current)) / Decimal(repr(prior)) - 1)
    percentage = change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return float(max(percentage, 0))


def adjust_la_amount_for_inflation(prior_amount: float, percentage: float) -> float:
    """Apply a La. R.S. 47:294(B) / 47:44.1(A) adjustment to a prior amount.

    RIB 26-019's amounts are the adjusted amounts rounded to the nearest
    dollar, with half dollars rounding up: $12,500 x 1.027 = $12,837.50
    became $12,838. The arithmetic is decimal because in binary floating
    point 12,500 x 1.027 is just below 12,837.5 and would round down.
    """
    adjusted = Decimal(str(prior_amount)) * (100 + Decimal(str(percentage))) / 100
    return float(adjusted.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def extend_la_cpi_u_indexed_amounts(parameters: ParameterNode, end_year: int) -> None:
    """Project Louisiana's CPI-U-indexed standard deduction and retirement cap.

    Each year after the last LDR-published amount, the single and
    married-separate standard deduction (R.S. 47:294(A)(1)) and the age-65
    retirement income exemption (R.S. 47:44.1(A)) become the prior year's
    amount adjusted by the prior calendar year's CPI-U percentage increase
    (see ``get_la_cpi_u_percentage_increase``), rounded to the nearest
    dollar. The joint, head of household and surviving spouse deduction is
    200% of the single amount (R.S. 47:294(A)(2)), so it doubles the rounded
    single amount rather than being adjusted on its own. Amounts encoded in
    the YAML take precedence for their own years.

    Like the other projections in this module, the values are fixed when
    the parameter tree is built. A reform that changes the single amount
    does not carry through to the other filing statuses or later years.
    """
    la = parameters.gov.states.la.tax.income
    cpi = parameters.gov.bls.cpi
    standard = la.deductions.standard.amount
    retirement_caps = [
        bracket.amount
        for bracket in la.exempt_income.retirement.cap.brackets
        if bracket.threshold(f"{end_year}-01-01") == 65
    ]
    if len(retirement_caps) != 1:
        raise ValueError(
            "Expected one age-65 bracket in the Louisiana retirement income "
            f"exemption cap; found {len(retirement_caps)}."
        )
    percentages = {}
    for parameter in (standard.SINGLE, retirement_caps[0]):
        first_projected_year = 1 + max(
            int(value.instant_str[:4]) for value in parameter.values_list
        )
        for year in range(first_projected_year, end_year + 1):
            if year - 1 not in percentages:
                percentages[year - 1] = get_la_cpi_u_percentage_increase(cpi, year - 1)
            parameter.update(
                period=f"year:{year}-01-01:1",
                value=adjust_la_amount_for_inflation(
                    parameter(f"{year - 1}-01-01"), percentages[year - 1]
                ),
            )
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )
    for parameter, share_of_single in (
        (standard.SEPARATE, 1),
        (standard.JOINT, 2),
        (standard.HEAD_OF_HOUSEHOLD, 2),
        (standard.SURVIVING_SPOUSE, 2),
    ):
        first_projected_year = 1 + max(
            int(value.instant_str[:4]) for value in parameter.values_list
        )
        for year in range(first_projected_year, end_year + 1):
            parameter.update(
                period=f"year:{year}-01-01:1",
                value=share_of_single * standard.SINGLE(f"{year}-01-01"),
            )
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def get_september_cpi_u_values(cpi: ParameterNode, year: int) -> Tuple[float, float]:
    """The CPI-U for September two years and one year before ``year``.

    CMS indexes the Medicaid home equity limits and the Part D low-income
    subsidy resource limits for ``year`` by the change from September of
    ``year - 2`` to September of ``year - 1`` in the not seasonally adjusted
    CPI-U. ``cpi`` is the ``gov.bls.cpi`` node. The published Septembers in
    ``cpi_u_nsa_september`` are used when both are available. Otherwise both
    Septembers come from the model's not seasonally adjusted CPI-U series
    through ``get_projected_cpi_u_for_month``, so the two are never mixed.
    CBO supplies annual averages for projected months, so those months have
    no seasonal pattern. Returns ``(prior September, later September)``.
    """
    september = cpi.cpi_u_nsa_september
    # Only September instants are BLS values, so any other instant is
    # skipped. The published years skip 1989 to 2017, so a year uses them
    # only when both of its Septembers are published; otherwise a missing
    # year would read the last September before it.
    published = {
        int(value.instant_str[:4])
        for value in september.values_list
        if value.instant_str.endswith("-09-01")
    }
    if {year - 2, year - 1} <= published:
        return september(f"{year - 2}-09-01"), september(f"{year - 1}-09-01")
    return (
        get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year - 2}-09-01")),
        get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year - 1}-09-01")),
    )


def extend_nm_cpi_u_indexed_amounts(parameters: ParameterNode, end_year: int) -> None:
    """Project the New Mexico rebate and child credit under NMSA 7-2-14(F)
    and 7-2-18.34(D). FYI-109 (October 2026), pp. 2-3, identifies the
    respective September CPI-U bases as 2021 and 2022.
    """
    tax = parameters.gov.states.nm.tax.income
    cpi = parameters.gov.bls.cpi
    # Use the original table each year. Only the minimum depends on the
    # preceding amount. Keep exact ratios through the whole-dollar floor.
    septembers = {}
    schedules = (
        (tax.rebates.low_income.amount.children.values(), 2021, 2021, end_year),
        ((tax.credits.ctc.amount,), 2023, 2022, min(end_year, 2031)),
    )
    for scales, table_year, base_year, last_year in schedules:
        base = Fraction(str(cpi.cpi_u_nsa_september(f"{base_year}-09-01")))
        for scale in scales:
            for bracket in scale.brackets:
                amount = bracket.amount
                original = amount(f"{table_year}-01-01")
                if not original:
                    continue
                published = max(int(v.instant_str[:4]) for v in amount.values_list)
                previous = amount(f"{published}-01-01")
                for year in range(published + 1, last_year + 1):
                    if year not in septembers:
                        _, current = get_september_cpi_u_values(cpi, year)
                        septembers[year] = Fraction(str(current))
                    projected = original * septembers[year] // base
                    previous = max(previous, projected)
                    amount.update(start=instant(f"{year}-01-01"), value=previous)


def get_cms_cpi_u_percentage_increase(cpi: ParameterNode, year: int) -> float:
    """The CPI-U percentage increase CMS applies to ``year``'s home equity limits.

    42 USC 1396p(f)(1)(C) increases the Medicaid long-term care home equity
    limits "from year to year based on the percentage increase in the consumer
    price index for all urban consumers ... rounded to the nearest $1,000".
    CMS's annual SSI and spousal impoverishment bulletins report a "CPI
    Increase" for each year to one decimal place: 1.7% for 2020, 1.4% for
    2021, 5.4% for 2022, 2.4% for 2025 and 3.0% for 2026. Each is the
    September-to-September change in the not seasonally adjusted CPI-U ending
    the September before the year, rounded to one decimal place. CMS applies
    the rounded percentage: $893,000 x 1.014 = $905,502 became the published
    2021 maximum of $906,000, where the unrounded 1.371% would give $905,000.
    A fall in the index is not an increase, so the percentage is never
    negative.

    ``cpi`` is the ``gov.bls.cpi`` node; see ``get_september_cpi_u_values``
    for where the Septembers come from.
    """
    prior, current = get_september_cpi_u_values(cpi, year)
    change = 100 * (Decimal(repr(current)) / Decimal(repr(prior)) - 1)
    percentage = change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return float(max(percentage, 0))


def get_statutory_home_equity_cpi_u_multiplier(
    cpi: ParameterNode, year: int
) -> Decimal:
    """Direct 42 USC 1396p(f)(1)(C) year-to-year CPI-U multiplier without 0.1% rounding.

    42 USC 1396p(f)(1)(C) increases the home equity limits from year to year
    based on the percentage increase in CPI-U (all items; U.S. city average),
    rounded to the nearest $1,000, without intermediate 0.1% rounding. A fall
    in the index is not an increase, so the multiplier is floored at 1.
    """
    september = cpi.cpi_u_nsa_september
    published = {int(value.instant_str[:4]) for value in september.values_list}
    if {year - 2, year - 1} <= published:
        current = september(f"{year - 1}-09-01")
        prior = september(f"{year - 2}-09-01")
    else:
        current = get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year - 1}-09-01"))
        prior = get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{year - 2}-09-01"))
    ratio = Decimal(repr(current)) / Decimal(repr(prior))
    return max(ratio, Decimal(1))


def adjust_home_equity_limit_for_inflation(
    prior_amount: float, percentage: float
) -> float:
    """Apply a 42 USC 1396p(f)(1)(C) increase, rounded to the nearest $1,000."""
    adjusted = Decimal(str(prior_amount)) * (100 + Decimal(str(percentage))) / 100
    thousands = (adjusted / 1_000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(thousands * 1_000)


def adjust_home_equity_limit_by_multiplier(
    prior_amount: float, multiplier: Decimal
) -> float:
    """Apply a direct unrounded 42 USC 1396p(f)(1)(C) CPI-U ratio, rounded to $1,000."""
    adjusted = Decimal(str(prior_amount)) * multiplier
    thousands = (adjusted / 1_000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return float(thousands * 1_000)


# 42 U.S.C. § 1396p(f)(1)(A)-(C): statutory home equity bases ($500,000 minimum,
# $750,000 state-option maximum / agricultural) indexed from September 2009
# CPI-U beginning in 2011, rounded once to the nearest $1,000.
STATUTORY_HOME_EQUITY_MINIMUM_BASE = Decimal(500_000)
STATUTORY_HOME_EQUITY_MAXIMUM_BASE = Decimal(750_000)
STATUTORY_HOME_EQUITY_CPI_BASE_YEAR = 2009

# P.L. 119-21 section 71108(c): the $1,000,000 cap on non-agricultural homes
# applies beginning January 1, 2028.
HOME_EQUITY_NON_AGRICULTURAL_CAP_START_YEAR = 2028


def get_statutory_home_equity_cumulative_cpi_u_multiplier(
    cpi: ParameterNode, year: int
) -> Decimal:
    """Cumulative 42 USC 1396p(f)(1)(C) CPI-U multiplier from September 2009.

    Matches RuleSpec (``us/statutes/42/1396p/f.yaml``) by applying one common
    cumulative CPI-U factor to the statutory $500,000 and $750,000 bases,
    using published BLS September NSA CPI-U where available and chaining
    projected CPI-U growth from the last published September thereafter.
    """
    september = cpi.cpi_u_nsa_september
    published = {int(value.instant_str[:4]) for value in september.values_list}
    base_val = Decimal(repr(september(f"{STATUTORY_HOME_EQUITY_CPI_BASE_YEAR}-09-01")))
    ref_year = year - 1
    if ref_year in published:
        current = Decimal(repr(september(f"{ref_year}-09-01")))
    else:
        last_pub = max(published)
        last_pub_val = Decimal(repr(september(f"{last_pub}-09-01")))
        proj_ref = Decimal(
            repr(get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{ref_year}-09-01")))
        )
        proj_last = Decimal(
            repr(get_projected_cpi_u_for_month(cpi.cpi_u, instant(f"{last_pub}-09-01")))
        )
        current = last_pub_val * (proj_ref / proj_last)
    return max(current / base_val, Decimal(1))


def extend_medicaid_home_equity_limits(
    parameters: ParameterNode, end_year: int
) -> None:
    """Project the CPI-indexed Medicaid long-term care home equity limits.

    Under 42 U.S.C. section 1396p(f)(1)(A)-(C) and RuleSpec
    (``us/statutes/42/1396p/f.yaml``), years after each limit's encoded
    historical values apply one common cumulative CPI-U multiplier from the
    September 2009 statutory base directly to the $500,000 (minimum) and
    $750,000 (maximum / agricultural) statutory bases, rounded once to the
    nearest $1,000 effective January 1 (no intermediate 0.1% CPI rounding and
    no year-by-year intermediate $1,000 rounding; conflict
    ``us:medicaid-ltss-home-equity-indexing-cms-vs-statute``). When a synthetic
    parameter tree omits September 2009 CPI-U, falls back to cumulative
    unrounded compounding from the last encoded year's limit. Before P.L.
    119-21 section 71108 caps non-agricultural homes at $1,000,000 beginning in
    2028, each year before the cap with no non-agricultural value in the YAML
    takes the agricultural projection. Amounts encoded in the YAML take
    precedence for their own years.

    Like the other projections in this module, the values are fixed when the
    parameter tree is built.
    """
    home_equity = parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
    cpi = parameters.gov.bls.cpi
    agricultural = home_equity.agricultural_limit
    september = cpi.cpi_u_nsa_september
    published_years = {int(value.instant_str[:4]) for value in september.values_list}
    use_statutory_base = STATUTORY_HOME_EQUITY_CPI_BASE_YEAR in published_years
    multipliers = {}
    cum_multipliers = {}
    for parameter, statutory_base in (
        (home_equity.minimum_limit, STATUTORY_HOME_EQUITY_MINIMUM_BASE),
        (agricultural, STATUTORY_HOME_EQUITY_MAXIMUM_BASE),
    ):
        base_year = max(int(value.instant_str[:4]) for value in parameter.values_list)
        base_amount = parameter(f"{base_year}-01-01")
        cum_multiplier = Decimal(1)
        for year in range(base_year + 1, end_year + 1):
            if use_statutory_base:
                if year not in cum_multipliers:
                    cum_multipliers[year] = (
                        get_statutory_home_equity_cumulative_cpi_u_multiplier(cpi, year)
                    )
                projected = adjust_home_equity_limit_by_multiplier(
                    statutory_base, cum_multipliers[year]
                )
            else:
                if year not in multipliers:
                    multipliers[year] = get_statutory_home_equity_cpi_u_multiplier(
                        cpi, year
                    )
                cum_multiplier *= multipliers[year]
                projected = adjust_home_equity_limit_by_multiplier(
                    base_amount, cum_multiplier
                )
            parameter.update(
                period=f"year:{year}-01-01:1",
                value=projected,
            )
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )
    non_agricultural = home_equity.limit
    encoded_years = {
        int(value.instant_str[:4]) for value in non_agricultural.values_list
    }
    for year in range(
        min(encoded_years) + 1, HOME_EQUITY_NON_AGRICULTURAL_CAP_START_YEAR
    ):
        if year not in encoded_years:
            non_agricultural.update(
                period=f"year:{year}-01-01:1",
                value=agricultural(f"{year}-01-01"),
            )


def adjust_part_d_lis_resource_limit_for_inflation(
    prior_limit: float, prior_september: float, current_september: float
) -> float:
    """Raise a Part D low-income subsidy resource limit for one year.

    42 U.S.C. 1395w-114(a)(3)(E)(i)(II) and 42 CFR 423.773(d)(2)(ii) increase
    the previous year's limit "by the annual percentage increase in the
    consumer price index (all items, U.S. city average) as of September of
    the previous year, rounded to the nearest multiple of $10". The increase
    is the unrounded ratio of the two Septembers. CMS's CY 2026 memo reports
    it as 3.01% (324.800 / 315.301), but the published $16,590 is $16,100
    times the unrounded 1.030127 ($16,585.04), where 1.0301 would give
    $16,584.61 and so $16,580. A fall in the index is not an increase, so the
    limit never falls: SSA kept the 2009 and 2015 limits for 2010 and 2016.
    The arithmetic is exact (each input is read as the decimal it prints
    as), with halves rounding up, so a product that ends in exactly $5 rounds
    up as it does on paper.
    """
    ratio = max(
        Fraction(repr(float(current_september)))
        / Fraction(repr(float(prior_september))),
        1,
    )
    adjusted = Fraction(repr(float(prior_limit))) * ratio
    tens = math.floor(adjusted / 10 + Fraction(1, 2))
    return float(tens * 10)


def extend_part_d_lis_resource_limits(parameters: ParameterNode, end_year: int) -> None:
    limits = parameters.gov.hhs.medicare.part_d.low_income_subsidy.eligibility.resources.limit
    extend_medicare_resource_limits(limits, parameters.gov.bls.cpi, end_year)


def extend_medicare_resource_limits(
    limits: ParameterNode, cpi: ParameterNode, end_year: int
) -> None:
    """Project the CPI-indexed resource limits for Extra Help or Medicare Savings Programs.

    Each year after the last value in the YAML, the individual and couple
    limits each become the previous year's limit raised by the change from
    September two years before to September one year before (see
    ``get_september_cpi_u_values``), never lowered, and rounded to the
    nearest $10 (see ``adjust_part_d_lis_resource_limit_for_inflation``),
    effective January 1. Amounts encoded in the YAML take precedence for
    their own years.

    Like the other projections in this module, the values are fixed when the
    parameter tree is built: a reform that changes one year's limit does not
    carry through to later years.
    """
    for limit in (limits.individual, limits.couple):
        first_projected_year = 1 + max(
            int(value.instant_str[:4]) for value in limit.values_list
        )
        for year in range(first_projected_year, end_year + 1):
            prior_september, current_september = get_september_cpi_u_values(cpi, year)
            limit.update(
                period=f"year:{year}-01-01:1",
                value=adjust_part_d_lis_resource_limit_for_inflation(
                    limit(f"{year - 1}-01-01"), prior_september, current_september
                ),
            )
        limit.update(
            start=instant(f"{end_year}-01-01"),
            value=limit(f"{end_year}-01-01"),
        )


def get_cms_spousal_impoverishment_multiplier(
    parameters: ParameterNode, year: int
) -> float:
    """CMS's cumulative 42 USC 1396r-5(g) CPI-U adjustment multiplier.

    The statutory CSRA and MMMNA bases are adjusted by CPI-U growth from
    September 1988 to September before the eligibility year. CMS's annual
    bulletins state this cumulative percentage to one decimal place: the 2026
    increase is 171.1%, giving a multiplier of 2.711. This function serves only
    the years after the last published standard, and rounds the percentage
    only when federal.indexing.percentage_rounding_interval is positive (it is
    0). This cumulative calculation avoids compounding rounded annual
    increases.

    Published not-seasonally-adjusted Septembers take precedence. Beyond the
    last publication, the model's projected CPI-U growth is applied to that
    published NSA level. Normalizing the forecast at the last common month
    avoids treating the SA/NSA level difference as future inflation.
    """
    cpi = parameters.gov.bls.cpi
    indexing = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal.indexing
    date = f"{year}-01-01"
    base_year = int(indexing.base_year(date))
    reference_month = int(indexing.reference_month(date))
    rounding_interval = Decimal(str(indexing.percentage_rounding_interval(date)))
    base_date = f"{base_year}-{reference_month:02d}-01"
    current_date = f"{year - 1}-{reference_month:02d}-01"
    september = cpi.cpi_u_nsa_september
    published_dates = {value.instant_str for value in september.values_list}
    base = Decimal(str(september(base_date)))
    if current_date in published_dates:
        current = Decimal(str(september(current_date)))
    else:
        anchor_date = max(date for date in published_dates if date < current_date)
        anchor = Decimal(str(september(anchor_date)))
        projected_current = Decimal(
            str(get_projected_cpi_u_for_month(cpi.cpi_u, instant(current_date)))
        )
        projected_anchor = Decimal(
            str(get_projected_cpi_u_for_month(cpi.cpi_u, instant(anchor_date)))
        )
        current = anchor * projected_current / projected_anchor
    if rounding_interval > 0:
        change = 100 * (current / base - 1)
        rounded_change = (change / rounding_interval).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        ) * rounding_interval
        return float(1 + max(rounded_change, 0) / 100)
    return float(max(current / base, Decimal(1)))


def extend_medicaid_spousal_impoverishment_standards(
    parameters: ParameterNode, end_year: int
) -> None:
    """Project federal CSRA bounds and the MMMNA maximum under 1396r-5(g).

    Each unpublished year's standards apply the cumulative CPI-U multiplier
    to the statutory dollar bases, effective January 1. Explicit values
    encoded in YAML take precedence for their years. July's minimum MMMNA
    follows the separate poverty-guideline schedule and is not changed here.

    Like the other projections in this module, the values are fixed when the
    parameter tree is built; later reforms can override individual years.
    """
    federal = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal
    multipliers = {}
    for parameter, statutory_base in (
        (federal.csra.minimum, federal.csra.minimum_base),
        (federal.csra.maximum, federal.csra.maximum_base),
        (federal.mmmna.maximum, federal.mmmna.maximum_base),
    ):
        first_projected_year = 1 + max(
            int(value.instant_str[:4]) for value in parameter.values_list
        )
        for year in range(first_projected_year, end_year + 1):
            if year not in multipliers:
                multipliers[year] = get_cms_spousal_impoverishment_multiplier(
                    parameters, year
                )
            rounding_interval = Decimal(
                str(federal.indexing.percentage_rounding_interval(f"{year}-01-01"))
            )
            value = Decimal(str(statutory_base(f"{year}-01-01"))) * Decimal(
                str(multipliers[year])
            )
            if rounding_interval == 0:
                value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            parameter.update(period=f"year:{year}-01-01:1", value=float(value))
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def extend_wa_millionaires_standard_deduction(
    parameters: ParameterNode,
    end_year: int,
) -> None:
    """Project Washington's millionaires tax standard deduction.

    ESSB 6346, section 316, adjusts the deduction each odd-numbered October,
    beginning in 2029, using the latest CPI-W available on October 1 and its
    value 12 months earlier. The result is rounded to the nearest $1,000,
    cannot decrease, and applies in the following tax year.
    """
    ROUNDING_INTERVAL = 1_000
    deduction = parameters.gov.states.wa.tax.income.millionaires_tax.deductions.standard
    cpi_w = parameters.gov.bls.cpi.cpi_w
    current_amount = deduction("2028-01-01")

    for adjustment_year in range(2029, end_year, 2):
        determination_date = instant(f"{adjustment_year}-10-01")
        latest_cpi_instant = max(
            instant(value.instant_str)
            for value in cpi_w.values_list
            if instant(value.instant_str) <= determination_date
        )
        prior_cpi_instant = latest_cpi_instant.offset(-1, YEAR)
        inflation_factor = cpi_w(latest_cpi_instant) / cpi_w(prior_cpi_instant)
        proposed_amount = (
            round(current_amount * inflation_factor / ROUNDING_INTERVAL)
            * ROUNDING_INTERVAL
        )
        current_amount = max(current_amount, proposed_amount)
        effective_year = adjustment_year + 1
        deduction.update(
            start=instant(f"{effective_year}-01-01"),
            value=float(current_amount),
        )

    deduction.update(
        start=instant(f"{end_year}-01-01"),
        value=deduction(f"{end_year}-01-01"),
    )


# 42 U.S.C. 1395i-2(d)(4): an individual with 30 to 39 quarters of coverage
# pays the Part A premium reduced by 45 percent.
MEDICARE_PART_A_REDUCED_PREMIUM_SHARE = 0.55


def round_half_up(value: float, interval: float) -> float:
    """Round ``value`` to the nearest multiple of ``interval``, sending an
    amount midway between two multiples to the higher one, as 42 U.S.C.
    1395i-2(d)(2) does for the Part A premium and 1395e(b)(1) for the Part A
    deductible."""
    step = Decimal(repr(interval))
    return float(
        (Decimal(repr(value)) / step).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        * step
    )


def extend_medicare_part_a_premiums(parameters: ParameterNode, end_year: int) -> None:
    """Project the Medicare Part A full and reduced monthly premiums.

    Each year after the last CMS-published one, the full premium is the last
    published premium grown with the Medicare Trustees' projected standard
    premium, rounded to the nearest dollar with 50-cent amounts rounded up
    (42 U.S.C. 1395i-2(d)(2)). The reduced premium is the full premium less
    45 percent (1395i-2(d)(4)), rounded the same way; CMS's published
    reduced premiums follow that rule in every year from 2015 to 2026. CMS
    values encoded in the YAML take precedence for their own years.
    """
    part_a = parameters.gov.hhs.medicare.part_a
    series = parameters.calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee
    full, reduced = part_a.full_premium, part_a.reduced_premium

    def last_published_year(parameter: Parameter) -> int:
        return max(int(value.instant_str[:4]) for value in parameter.values_list)

    last_full_year = last_published_year(full)
    last_reduced_year = last_published_year(reduced)
    base_period = f"{last_full_year}-01-01"
    scale = full(base_period) / series(base_period)
    for year in range(last_full_year + 1, end_year + 1):
        period = f"{year}-01-01"
        full_premium = round_half_up(scale * series(period), 1)
        full.update(period=f"year:{period}:1", value=full_premium)
    for year in range(last_reduced_year + 1, end_year + 1):
        period = f"{year}-01-01"
        reduced.update(
            period=f"year:{period}:1",
            value=round_half_up(
                MEDICARE_PART_A_REDUCED_PREMIUM_SHARE * full(period), 1
            ),
        )
    for parameter in (full, reduced):
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def extend_medicare_part_a_deductible(parameters: ParameterNode, end_year: int) -> None:
    """Project the Medicare Part A inpatient hospital deductible.

    Each year after the last CMS-published one, the deductible is the last
    published deductible grown with the Medicare Trustees' projected
    deductible, rounded to the nearest multiple of $4. An amount midway
    between two multiples goes to the higher one (42 U.S.C. 1395e(b)(1)),
    which core's ``nearest`` uprating rounding would send to the even
    multiple. CMS values encoded in the YAML take precedence for their own
    years.
    """
    deductible = parameters.gov.hhs.medicare.part_a.deductible
    series = parameters.calibration.gov.hhs.cms.medicare_part_a_deductible
    last_year = max(int(value.instant_str[:4]) for value in deductible.values_list)
    base_period = f"{last_year}-01-01"
    scale = deductible(base_period) / series(base_period)
    for year in range(last_year + 1, end_year + 1):
        period = f"{year}-01-01"
        deductible.update(
            period=f"year:{period}:1",
            value=round_half_up(scale * series(period), 4),
        )
    deductible.update(
        start=instant(f"{end_year}-01-01"),
        value=deductible(f"{end_year}-01-01"),
    )


# 42 U.S.C. 1395r(i)(3)(C)(i)(III): the dollar amounts of the applicable
# percentage table for an unmarried individual, before the (5) inflation
# adjustment. The first is also the (2)(A) threshold amount.
MEDICARE_IRMAA_STATUTORY_AMOUNTS = (85_000, 107_000, 133_500, 160_000)
MEDICARE_IRMAA_STATUTORY_TOP_AMOUNT = 500_000
# 1395r(i)(5)(A): for 2020 on, CPI-U for the 12 months ending August of the
# preceding year over the 12 months ending August 2018. (5)(C): the $500,000
# amount is not adjusted before 2028, and from 2028 is adjusted against the 12
# months ending August 2026.
MEDICARE_IRMAA_CPI_BASE_YEAR = 2018
MEDICARE_IRMAA_FIRST_INDEXED_YEAR = 2020
MEDICARE_IRMAA_TOP_CPI_BASE_YEAR = 2026
MEDICARE_IRMAA_TOP_FIRST_INDEXED_YEAR = 2028
# 1395r(i)(3)(C)(i)(III): the applicable percentage of each adjusted tier, by
# bracket of each filing status's scale (the first bracket pays no
# adjustment). A married individual filing separately who lives with the
# spouse pays an adjustment only above the unmarried threshold amount
# ((i)(1)), which is above where (C)(iii) starts the 80 percent tier, so that
# scale has only the 80 and 85 percent tiers.
MEDICARE_IRMAA_APPLICABLE_PERCENTAGES = {
    "single": (0.35, 0.50, 0.65, 0.80, 0.85),
    "joint": (0.35, 0.50, 0.65, 0.80, 0.85),
    "head_of_household": (0.35, 0.50, 0.65, 0.80, 0.85),
    "surviving_spouse": (0.35, 0.50, 0.65, 0.80, 0.85),
    "separate": (0.80, 0.85),
}


def round_medicare_irmaa_amount(amount: float) -> float:
    """Round an adjusted dollar amount to the nearest multiple of $1,000.

    42 U.S.C. 1395r(i)(5)(B) names no rule for an amount midway between two
    multiples; it rounds up here.
    """
    return float(
        (Decimal(repr(amount)) / 1_000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        * 1_000
    )


def get_medicare_irmaa_unmarried_amounts(
    parameters: ParameterNode, year: int
) -> Tuple[Tuple[float, ...], float]:
    """The unmarried dollar amounts of the IRMAA table for ``year``.

    Returns the four amounts above which the 35, 50, 65 and 80 percent tiers
    begin, and the amount at which the 85 percent tier begins, each adjusted
    under 42 U.S.C. 1395r(i)(5): increased by the percentage (if any) by which
    average CPI-U for the 12 months ending August of the preceding year
    exceeds its base-period average, then rounded to the nearest $1,000.
    """
    if year < MEDICARE_IRMAA_FIRST_INDEXED_YEAR:
        raise ValueError(
            f"1395r(i)(5) adjusts against August 2018 only from "
            f"{MEDICARE_IRMAA_FIRST_INDEXED_YEAR}; got {year}."
        )
    window = get_cpi_u_average_for_12_months_ending_august(parameters, year - 1)

    def adjust(amount: int, base_year: int) -> float:
        base = get_cpi_u_average_for_12_months_ending_august(parameters, base_year)
        return round_medicare_irmaa_amount(amount * (1 + max(window / base - 1, 0)))

    lower = tuple(
        adjust(amount, MEDICARE_IRMAA_CPI_BASE_YEAR)
        for amount in MEDICARE_IRMAA_STATUTORY_AMOUNTS
    )
    if year < MEDICARE_IRMAA_TOP_FIRST_INDEXED_YEAR:
        top = float(MEDICARE_IRMAA_STATUTORY_TOP_AMOUNT)
    else:
        top = adjust(
            MEDICARE_IRMAA_STATUTORY_TOP_AMOUNT, MEDICARE_IRMAA_TOP_CPI_BASE_YEAR
        )
    return lower, top


def get_medicare_irmaa_thresholds(
    lower: Tuple[float, ...], top: float
) -> Dict[str, Tuple[float, ...]]:
    """Bracket thresholds of each filing status's IRMAA scale.

    The first four tiers cover income "more than" a dollar amount and the top
    tier income of "at least" its amount (42 U.S.C. 1395r(i)(3)(C)(i)(III)).
    A bracket applies from its threshold, so, as in the published years, the
    first four thresholds sit $1 above their amounts.
    """
    if lower[3] - lower[0] >= lower[0]:
        raise ValueError(
            "The married filing separately scale assumes its 80 percent tier "
            "starts below the unmarried threshold amount."
        )
    unmarried = (0, *(amount + 1 for amount in lower), top)
    return {
        "single": unmarried,
        "head_of_household": unmarried,
        "surviving_spouse": unmarried,
        # (C)(ii): twice the unmarried amounts for the calendar year, but 150 percent
        # of the unmarried top amount for the calendar year (the $500,000 amount as
        # adjusted under (5)(C)). Under (5)(B), the Secretary rounds only amounts
        # increased under (A) or (C).
        "joint": (0, *(2 * amount + 1 for amount in lower), 1.5 * top),
        # (C)(iii): each amount less the unmarried threshold amount, with no
        # adjustment at or below that threshold ((i)(1)).
        "separate": (0, lower[0] + 1, top - lower[0]),
    }


def extend_medicare_irmaa_thresholds(parameters: ParameterNode, end_year: int) -> None:
    """Project the Medicare Part B and Part D IRMAA income thresholds.

    Part D uses the Part B thresholds (42 U.S.C. 1395w-113(a)(7)(A) and
    (B)(i)(I)). Each year after the last CMS-published one is computed from
    the statutory amounts (see ``get_medicare_irmaa_unmarried_amounts``)
    rather than chained from the prior year's rounded values. CMS values
    encoded in the YAML take precedence for their own years.
    """
    medicare = parameters.gov.hhs.medicare
    thresholds_by_year = {}
    for program in (medicare.part_b, medicare.part_d):
        for name, scale in program.irmaa.children.items():
            if name not in MEDICARE_IRMAA_APPLICABLE_PERCENTAGES:
                raise ValueError(f"Unexpected Medicare IRMAA scale: {name}.")
            for index, bracket in enumerate(scale.brackets):
                threshold = bracket.threshold
                first_projected_year = 1 + max(
                    int(value.instant_str[:4]) for value in threshold.values_list
                )
                for year in range(first_projected_year, end_year + 1):
                    if year not in thresholds_by_year:
                        thresholds_by_year[year] = get_medicare_irmaa_thresholds(
                            *get_medicare_irmaa_unmarried_amounts(parameters, year)
                        )
                    year_thresholds = thresholds_by_year[year][name]
                    if len(year_thresholds) != len(scale.brackets):
                        raise ValueError(
                            f"Expected {len(year_thresholds)} brackets in the "
                            f"{name} Medicare IRMAA scale; found "
                            f"{len(scale.brackets)}."
                        )
                    threshold.update(
                        period=f"year:{year}-01-01:1",
                        value=float(year_thresholds[index]),
                    )
                threshold.update(
                    start=instant(f"{end_year}-01-01"),
                    value=threshold(f"{end_year}-01-01"),
                )


def get_medicare_part_d_irmaa_amount(
    base_beneficiary_premium: float,
    applicable_percentage: float,
    base_percent: float,
) -> float:
    """One Part D income-related monthly adjustment amount.

    42 U.S.C. 1395w-113(a)(7)(B): the base beneficiary premium times the
    applicable percentage less the base beneficiary premium percent, divided
    by that percent. CMS publishes the amounts to the nearest 10 cents.
    """
    premium = Decimal(repr(base_beneficiary_premium))
    applicable = Decimal(repr(applicable_percentage))
    base = Decimal(repr(base_percent))
    amount = premium * (applicable - base) / base
    return float(amount.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def extend_medicare_part_d_irmaa_amounts(
    parameters: ParameterNode, end_year: int
) -> None:
    """Project the Medicare Part D income-related monthly adjustment amounts.

    Each year after the last CMS-published one applies 42 U.S.C.
    1395w-113(a)(7)(B) to the Medicare Trustees' projected base beneficiary
    premium. The base beneficiary premium percent falls from 25.5 percent to
    the (a)(9) percent in 2030, which raises every amount; the Trustees
    expect 20 percent. CMS values encoded in the YAML take precedence for
    their own years.
    """
    base_beneficiary_premium = parameters.calibration.gov.hhs.cms.medicare_part_d_base_beneficiary_premium_per_enrollee
    part_d = parameters.gov.hhs.medicare.part_d
    for name, scale in part_d.irmaa.children.items():
        applicable_percentages = MEDICARE_IRMAA_APPLICABLE_PERCENTAGES.get(name)
        if applicable_percentages is None or len(applicable_percentages) != len(
            scale.brackets[1:]
        ):
            raise ValueError(
                f"Unexpected Medicare Part D IRMAA scale or bracket count: {name}."
            )
        for bracket, applicable_percentage in zip(
            scale.brackets[1:], applicable_percentages
        ):
            amount = bracket.amount
            first_projected_year = 1 + max(
                int(value.instant_str[:4]) for value in amount.values_list
            )
            for year in range(first_projected_year, end_year + 1):
                period = f"{year}-01-01"
                amount.update(
                    period=f"year:{period}:1",
                    value=get_medicare_part_d_irmaa_amount(
                        base_beneficiary_premium(period),
                        applicable_percentage,
                        part_d.base_beneficiary_premium_percent(period),
                    ),
                )
            amount.update(
                start=instant(f"{end_year}-01-01"),
                value=amount(f"{end_year}-01-01"),
            )


def long_range_growth_rate(
    year: int,
    last_projected_year: int,
    short_range_growth: float,
    long_range_growth: Mapping[int, float],
) -> float:
    """Annual growth rate for a year after the last projected year, on a path
    that glides from the short-range rate to long-range rates.

    The knots are (last_projected_year, short_range_growth) and each
    (year, rate) in long_range_growth. The Medicare Trustees interpolate
    between their short-range and long-range rates; this path is linear
    between adjacent knots, and holds the last knot's rate after it. It
    rejects a NaN or infinite rate and any rate at or below -1, which would
    make a year's growth factor zero or negative.
    """
    knots = sorted(long_range_growth.items())
    if not knots or knots[0][0] <= last_projected_year:
        raise ValueError("Long-range growth knots must follow the last projected year.")
    rates = [short_range_growth, *(rate for _, rate in knots)]
    if not all(math.isfinite(rate) and rate > -1 for rate in rates):
        raise ValueError(f"Growth rates must exceed -1 and stay finite; got {rates}.")
    if year <= last_projected_year:
        raise ValueError(
            "Long-range growth applies only after the last projected year."
        )
    previous_year, previous_rate = last_projected_year, short_range_growth
    for knot_year, knot_rate in knots:
        if year == knot_year:
            return knot_rate
        if year < knot_year:
            share = (year - previous_year) / (knot_year - previous_year)
            return previous_rate + share * (knot_rate - previous_rate)
        previous_year, previous_rate = knot_year, knot_rate
    return previous_rate


def extend_parameter_values(
    parameter: Parameter,
    last_projected_year: int,
    end_year: int,
    period_month: int = 1,
    period_day: int = 1,
    growth_years: Optional[Tuple[int, int]] = None,
    long_range_growth: Optional[Mapping[int, float]] = None,
) -> None:
    """
    Extend a parameter's values from last_projected_year to end_year. The
    short-range rate is the growth between growth_years (by default the last
    two projected years). It repeats in every year or, given
    long_range_growth, glides through the knots. Years after end_year hold
    its value.

    Args:
        parameter: The parameter to extend
        last_projected_year: The last year with actual/projected values
        end_year: The year to extend values through
        period_month: The month for the period (default 1 for January)
        period_day: The day for the period (default 1)
        growth_years: Optional (earlier, later) pair of consecutive years, no
            later than last_projected_year, to measure the short-range rate
            between, instead of the last two projected years. Callers pass
            it when the final actual embeds a one-off level shift that
            should not compound in the long-run extension.
        long_range_growth: Optional {year: annual growth rate} knots. With
            knots, growth moves from the measured short-range rate in
            last_projected_year through the knots (see
            long_range_growth_rate) instead of repeating the short-range
            rate every year.
    """
    # Measure the short-range growth rate between growth_years
    date_format = f"-{period_month:02d}-{period_day:02d}"
    if growth_years is None:
        growth_years = (last_projected_year - 1, last_projected_year)
    earlier_year, later_year = growth_years
    if later_year != earlier_year + 1 or later_year > last_projected_year:
        raise ValueError(
            "growth_years must name consecutive years ending no later than "
            f"{last_projected_year}; got {growth_years}."
        )
    earlier_date = f"{earlier_year}{date_format}"
    earlier_value = parameter(earlier_date)
    if earlier_value == 0:
        raise ValueError(
            f"{parameter.name} value on {earlier_date} is zero and cannot be used "
            "to measure growth."
        )
    later_value = parameter(f"{later_year}{date_format}")
    growth_rate = later_value / earlier_value

    # Apply growth rate for years beyond projections
    for year in range(last_projected_year + 1, end_year + 1):
        previous_value = parameter(f"{year - 1}{date_format}")
        if long_range_growth is None:
            new_value = previous_value * growth_rate
        else:
            new_value = previous_value * (
                1
                + long_range_growth_rate(
                    year, last_projected_year, growth_rate - 1, long_range_growth
                )
            )
        parameter.update(period=f"year:{year}{date_format}:1", value=new_value)

    # Set the final value for periods after the last year
    final_value = parameter(f"{end_year}{date_format}")
    parameter.update(start=instant(f"{end_year}{date_format}"), value=final_value)


def round_social_security_payroll_cap(amount: float) -> float:
    """Round a contribution and benefit base to the statutory $300 increment."""
    return round_social_security_amount(amount, 300)


def round_social_security_amount(amount: float, increment: int) -> float:
    """Round a Social Security automatic-determination amount."""
    quotient = amount / increment
    floored = math.floor(quotient)
    fractional = quotient - floored

    if fractional < 0.5:
        return floored * increment
    return (floored + 1) * increment


# Copies of the payroll cap that ``system.py`` takes after building current law
# and before applying reforms, so policy reforms leave them at current law.
# Each has its own reader, so a policy that edits one copy leaves the others
# alone. A scenario reform that extends the cap on other economic assumptions
# extends each copy too, from the copy's own values.
CURRENT_LAW_PAYROLL_CAP_COPIES = {
    "gov.contrib.ssa.owners_draw.current_law_cap": (
        "Current-law OASDI cap preserved for owners' draw"
    ),
    "gov.simulation.employer_payroll_tax_incidence.current_law_cap": (
        "Current-law OASDI cap the employer payroll tax response holds cost at"
    ),
}


def extend_social_security_payroll_cap(
    parameters: ParameterNode,
    last_projected_year: int,
    end_year: int,
    *,
    cap: Optional[Parameter] = None,
) -> None:
    """
    Extend the Social Security contribution and benefit base through `end_year`.

    Follows 42 U.S.C. 430(b) on the projected national average wage index
    (NAWI): the base for year Y is the larger of the base in effect for Y - 1
    and the 1994 base ($60,600) times NAWI(Y - 2) / NAWI(1992), rounded to the
    nearest $300 (a multiple of $150 rounds up). 20 CFR 404.1048(b)(2)(i)
    still states the pre-1995 chained formula, which Pub. L. 103-296,
    sec. 321(g)(1), replaced for bases after 1994.

    `cap` defaults to `gov.irs.payroll.social_security.cap`. Pass another
    parameter that holds the base, such as a copy of it, to extend that
    parameter instead: the rule then reads its 1994 base and its value for
    Y - 1, and the NAWI.
    """
    if cap is None:
        cap = parameters.gov.irs.payroll.social_security.cap
    nawi = parameters.gov.ssa.nawi
    base_1994 = cap("1994-01-01")
    nawi_1992 = nawi("1992-01-01")

    for year in range(last_projected_year + 1, end_year + 1):
        current_cap = cap(f"{year - 1}-01-01")
        proposed_cap = round_social_security_payroll_cap(
            base_1994 * nawi(f"{year - 2}-01-01") / nawi_1992
        )
        cap.update(
            period=f"year:{year}-01-01:1",
            value=max(current_cap, proposed_cap),
        )

    final_value = cap(f"{end_year}-01-01")
    cap.update(start=instant(f"{end_year}-01-01"), value=final_value)


def extend_social_security_wage_indexed_parameters(
    parameters: ParameterNode,
    end_year: int,
    *,
    cap: Optional[Parameter] = None,
) -> None:
    """Extend SSA wage-indexed benefit parameters with statutory lag and rounding.

    The wage base for each year from 2027 is set to the contribution and
    benefit base. `cap` defaults to `gov.irs.payroll.social_security.cap`.
    Pass another parameter that holds the base, such as a copy of it, to read
    the wage base from that parameter instead, so a reform that changes only
    the payroll cap doesn't move the wage base when this runs after it.
    """
    ssa = parameters.gov.ssa
    social_security = ssa.social_security
    nawi = ssa.nawi

    wage_base = social_security.wage_base
    if cap is None:
        cap = parameters.gov.irs.payroll.social_security.cap
    qc_threshold = social_security.quarters_of_coverage_threshold
    earnings_test = social_security.earnings_test
    pia = social_security.pia.formula_factors
    sga = ssa.sga

    for year in range(2027, end_year + 1):
        period = f"year:{year}-01-01:1"
        determination_nawi = nawi(f"{year - 2}-01-01")

        wage_base.update(
            period=period,
            value=cap(f"{year}-01-01"),
        )

        qc_threshold.update(
            period=period,
            value=max(
                qc_threshold(f"{year - 1}-01-01"),
                round_social_security_amount(
                    250 * determination_nawi / nawi("1976-01-01"),
                    10,
                ),
            ),
        )

        earnings_test.exempt_amount_under_fra.update(
            period=period,
            value=max(
                earnings_test.exempt_amount_under_fra(f"{year - 1}-01-01"),
                MONTHS_IN_YEAR
                * round_social_security_amount(
                    670 * determination_nawi / nawi("1992-01-01"),
                    10,
                ),
            ),
        )
        earnings_test.exempt_amount_year_of_fra.update(
            period=period,
            value=max(
                earnings_test.exempt_amount_year_of_fra(f"{year - 1}-01-01"),
                MONTHS_IN_YEAR
                * round_social_security_amount(
                    2_500 * determination_nawi / nawi("2000-01-01"),
                    10,
                ),
            ),
        )

        pia.brackets[1].threshold.update(
            period=period,
            value=round_social_security_amount(
                180 * determination_nawi / nawi("1977-01-01"),
                1,
            ),
        )
        pia.brackets[2].threshold.update(
            period=period,
            value=round_social_security_amount(
                1_085 * determination_nawi / nawi("1977-01-01"),
                1,
            ),
        )

        sga.non_blind.update(
            period=period,
            value=max(
                sga.non_blind(f"{year - 1}-01-01"),
                round_social_security_amount(
                    700 * determination_nawi / nawi("1998-01-01"),
                    10,
                ),
            ),
        )
        sga.blind.update(
            period=period,
            value=max(
                sga.blind(f"{year - 1}-01-01"),
                round_social_security_amount(
                    930 * determination_nawi / nawi("1992-01-01"),
                    10,
                ),
            ),
        )

    for parameter in (
        wage_base,
        qc_threshold,
        earnings_test.exempt_amount_under_fra,
        earnings_test.exempt_amount_year_of_fra,
        pia.brackets[1].threshold,
        pia.brackets[2].threshold,
        sga.non_blind,
        sga.blind,
    ):
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def _exact_long_range_growth_rate(
    year: int,
    last_projected_year: int,
    short_range_growth: Fraction,
    long_range_growth: Mapping[int, Fraction],
) -> Fraction:
    """Exact rational counterpart to ``long_range_growth_rate`` so piecewise-
    linear glide interpolation stays exact through statutory half-up rounding."""
    knots = sorted(long_range_growth.items())
    if not knots or knots[0][0] <= last_projected_year:
        raise ValueError("Long-range growth knots must follow the last projected year.")
    rates = [short_range_growth, *(rate for _, rate in knots)]
    if not all(rate > -1 for rate in rates):
        raise ValueError(f"Growth rates must exceed -1; got {rates}.")
    if year <= last_projected_year:
        raise ValueError(
            "Long-range growth applies only after the last projected year."
        )
    previous_year, previous_rate = last_projected_year, short_range_growth
    for knot_year, knot_rate in knots:
        if year == knot_year:
            return knot_rate
        if year < knot_year:
            share = Fraction(year - previous_year, knot_year - previous_year)
            return previous_rate + share * (knot_rate - previous_rate)
        previous_year, previous_rate = knot_year, knot_rate
    return previous_rate


def _round_aca_applicable_percentage(rate: Fraction) -> float:
    """Round a non-negative rational ACA applicable percentage to the nearest
    0.01 percentage point (0.0001), half-up, per Rev. Proc. 2014-37 section 4.

    Using exact ``Fraction`` arithmetic avoids intermediate decimal/float
    truncation on repeating denominators (e.g. GDP = 39) that could shift an
    exact 0.00005 tie downward.
    """
    scaled = rate * 10_000
    rounded_bps = (2 * scaled.numerator + scaled.denominator) // (
        2 * scaled.denominator
    )
    return rounded_bps / 10_000


def extend_aca_required_contribution_percentage(
    parameters: ParameterNode, end_year: int = 2100
) -> None:
    """Project ACA applicable percentages and employer coverage affordability.

    Under 26 U.S.C. 36B(c)(2)(C)(iv), the employer affordability percentage
    uses the same indexing method, starting from its own last published value.

    Under 26 U.S.C. 36B(b)(3)(A)(ii), Rev. Proc. 2014-37 sections 3-4,
    90 FR 27074 (June 25, 2025, final adoption at 90 FR 27169), and Rev. Proc.
    2026-26 section 2, each tax year's applicable percentages are indexed by
    the multiplicative quotient of private health insurance spending per
    enrollee (excluding Medigap) growth over per-capita GDP growth for the
    preceding calendar year, rounded to the nearest 0.01 percentage point
    (0.0001) half-up.

    Forecast assumptions:
    - Cumulative splicing: Rev. Proc. 2014-37 section 4 describes multiplying
      the preceding year's calculated table and rounding the annual result
      while allowing annual NHEA data revisions (no single multiplier on the
      rounded 2026 table reproduces every published 2027 rate). On a fixed CMS
      projection vintage, this projection splices cumulatively onto the last
      IRS-published table to avoid multi-year rounding drift (chaining rounded
      annual projections would yield a 10.48% top rate in 2029 vs. 10.47%).
    - Failsafe exception: 26 U.S.C. 36B(b)(3)(A)(ii)(II)-(III) tests aggregate
      PTC plus CSR outlays against 0.504% of GDP annually. Treasury and IRS
      determined the failsafe exception applied for 2026 (Rev. Proc. 2025-25
      section 1) and 2027 (Rev. Proc. 2026-26 section 1); this baseline
      projection assumes the additional CPI adjustment continues not to apply
      after 2027.

    All IRS-published tables encoded in initial.yaml and final.yaml take
    precedence for their own years. For each year after the last published
    year through ``last_cms_year + 1`` (2035 under CMS NHE Projections
    2025-2034), each bracket rate is spliced cumulatively from the last
    published year using exact rational CMS NHE Table 17 (PHI excluding
    Medigap) and Table 1 (GDP per capita) ratios. For subsequent years through
    ``end_year``, the annual excess health-over-GDP ratio growth glides
    linearly from the last CMS NHE projected excess rate (2033-2034) to the
    2026 Medicare Trustees' multiplicative long-range excess growth rates
    (1.043/1.036 - 1 in calendar year 2050, 1.041/1.037 - 1 in calendar year
    2100), applied to the unrounded cumulative ratio before rounding half-up
    to 0.0001. Years after ``end_year`` hold ``end_year``'s values.
    """
    rcp = parameters.gov.aca.required_contribution_percentage
    cms = parameters.calibration.gov.hhs.cms
    phi = cms.phi_excluding_medigap_per_enrollee
    gdp = cms.gdp_per_capita

    def last_year_of(parameter: Parameter) -> int:
        if not parameter.values_list:
            raise ValueError(f"{parameter.name} holds no dated values.")
        return max(int(value.instant_str[:4]) for value in parameter.values_list)

    def explicit_january_values(parameter: Parameter) -> Dict[int, float]:
        return {
            int(value.instant_str[:4]): value.value
            for value in parameter.values_list
            if value.instant_str.endswith("-01-01")
        }

    def positive_fraction(
        parameter: Parameter, values_by_year: Mapping[int, float], year: int
    ) -> Fraction:
        period = f"{year}-01-01"
        if year not in values_by_year:
            raise ValueError(
                f"{parameter.name} is missing an explicit observation on {period}."
            )
        raw = values_by_year[year]
        if (
            raw is None
            or isinstance(raw, bool)
            or not isinstance(raw, (int, float))
            or not math.isfinite(raw)
            or raw <= 0
        ):
            raise ValueError(
                f"{parameter.name} on {period} must be positive and finite; "
                f"got {raw!r}."
            )
        return Fraction(Decimal(repr(raw)))

    esi = getattr(parameters.gov.aca, "esi_affordability_percentage", None)
    targets = [rcp.initial, rcp.final]
    if esi is not None:
        targets.append(esi)
    target_years = []
    for param in targets:
        last_year = last_year_of(param)
        anchor_year = getattr(param, "_aca_published_anchor_year", None) or last_year
        target_years.append((param, last_year, anchor_year))
    active_targets = [
        (param, last_year, anchor_year)
        for param, last_year, anchor_year in target_years
        if last_year < end_year
    ]
    if not active_targets:
        return

    # Validate all active rates before writing any projections.
    validated_bases = []
    for parameter, last_year, anchor_year in active_targets:
        raw_base_rates = parameter(f"{anchor_year}-01-01")
        if parameter is esi:
            raw_base_rates = [raw_base_rates]
        if not isinstance(raw_base_rates, (list, tuple)) or not raw_base_rates:
            raise ValueError(
                f"{parameter.name} on {anchor_year}-01-01 must be a non-empty "
                f"sequence of rates; got {raw_base_rates!r}."
            )
        base_rates = []
        for rate in raw_base_rates:
            if (
                isinstance(rate, bool)
                or not isinstance(rate, (int, float))
                or not math.isfinite(rate)
                or rate < 0
            ):
                raise ValueError(
                    f"{parameter.name} on {anchor_year}-01-01 contains an invalid "
                    f"rate: {rate!r}."
                )
            base_rates.append(Fraction(Decimal(repr(rate))))
        validated_bases.append((parameter, last_year, anchor_year, base_rates))

    phi_values = explicit_january_values(phi)
    gdp_values = explicit_january_values(gdp)
    last_cms_year = min(last_year_of(phi), last_year_of(gdp))
    min_ref_year = min(anchor_year - 1 for _, _, anchor_year in active_targets)
    max_ref_year = end_year - 1
    needs_glide = max_ref_year > last_cms_year

    cms_start = min(min_ref_year, last_cms_year - 1) if needs_glide else min_ref_year
    cms_end = last_cms_year if needs_glide else max_ref_year

    excess_index: Dict[int, Fraction] = {}
    for ref_year in range(cms_start, cms_end + 1):
        excess_index[ref_year] = positive_fraction(
            phi, phi_values, ref_year
        ) / positive_fraction(gdp, gdp_values, ref_year)

    if needs_glide:
        short_excess_growth = (
            excess_index[last_cms_year] / excess_index[last_cms_year - 1] - 1
        )
        for ref_year in range(last_cms_year + 1, max_ref_year + 1):
            excess_growth = _exact_long_range_growth_rate(
                ref_year,
                last_cms_year,
                short_excess_growth,
                ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH,
            )
            excess_index[ref_year] = excess_index[ref_year - 1] * (1 + excess_growth)

    for parameter, last_year, anchor_year, base_rates in validated_bases:
        # Preserve the original IRS-published anchor year so extending the same
        # tree further (to a later end_year) splices from the published anchor
        # rather than a prior rounded projection, while only writing years
        # strictly after the parameter's existing last dated entry so shorter
        # re-extensions or future reform overrides are never overwritten.
        parameter._aca_published_anchor_year = anchor_year
        base_index = excess_index[anchor_year - 1]
        for year in range(last_year + 1, end_year + 1):
            ratio = excess_index[year - 1] / base_index
            projected = [
                _round_aca_applicable_percentage(rate * ratio) for rate in base_rates
            ]
            parameter.update(
                period=f"year:{year}-01-01:1",
                value=projected[0] if parameter is esi else projected,
            )
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def extend_medicaid_totals(parameters: ParameterNode, end_year: int = 2100) -> None:
    """Project aggregate state Medicaid spending and enrollment totals through ``end_year``.

    Maintains ``calibration.gov.hhs.medicaid.totals`` (used for aggregate
    benchmarks and legacy ``medicaid_slcsp_state_denominator`` compatibility)
    on the same unwinding-bridged medical-cost path used by
    ``extend_medicaid_per_enrollee`` (which anchors ``medicaid_cost_if_enrolled``
    by state and cost group). Scaling ``totals.enrollment`` by national
    population growth and ``totals.spending`` by
    ``per_enrollee_growth * population_growth`` keeps implied statewide
    per-enrollee spending aligned with the bridged medical-cost path.

    Per-enrollee medical-cost growth uses:

    - Transitions into unwinding years (``MEDICAID_UNWINDING_BRIDGE_YEARS``,
      2024 and 2025): CMS NHE Table 1 per capita National Health Expenditures
      growth (``nhe_per_capita``), avoiding double-counting the post-PHE
      enrollment composition jump in Table 17 Medicaid $/enrollee.
    - All other years (2026-2034 CMS NHE Table 17 projections and the
      2035-2100 Medicare Trustees long-range health spending glide):
      ``medicaid_spending_per_enrollee`` growth.

    All existing dated entries (including any future or mid-year overrides)
    are preserved untouched; uncovered Januarys after each state's earliest
    authored year through ``end_year`` are projected from the latest active
    value preceding that January, stopping the day before any mid-year entry
    in the same calendar year. Years after ``end_year`` hold ``end_year``'s
    value unless a later authored entry exists. All inputs, computed state
    totals, and spending/enrollment pairings are validated before mutating
    either parameter tree. Callers must extend
    ``medicaid_spending_per_enrollee`` (and ``nhe_per_capita`` if bridging
    past 2034) through ``end_year`` first.
    """
    medicaid_totals = parameters.calibration.gov.hhs.medicaid.totals
    spending_node = medicaid_totals.spending
    enrollment_node = medicaid_totals.enrollment
    cms = parameters.calibration.gov.hhs.cms
    medicaid_pe = cms.medicaid_spending_per_enrollee
    nhe_pc = cms.nhe_per_capita
    population = parameters.calibration.gov.census.populations.total

    def explicit_january_values(parameter: Parameter) -> Dict[int, float]:
        return {
            int(value.instant_str[:4]): value.value
            for value in parameter.values_list
            if value.instant_str.endswith("-01-01")
        }

    def validate_positive(name: str, period: str, raw: object) -> float:
        if (
            raw is None
            or isinstance(raw, bool)
            or not isinstance(raw, (int, float))
            or not math.isfinite(raw)
            or raw <= 0
        ):
            raise ValueError(
                f"{name} on {period} must be positive and finite; got {raw!r}."
            )
        return float(raw)

    def validate_non_negative(name: str, period: str, raw: object) -> float:
        if (
            raw is None
            or isinstance(raw, bool)
            or not isinstance(raw, (int, float))
            or not math.isfinite(raw)
            or raw < 0
        ):
            raise ValueError(
                f"{name} on {period} must be non-negative and finite; got {raw!r}."
            )
        return float(raw)

    def parse_entries(parameter: Parameter):
        if not parameter.values_list:
            raise ValueError(f"{parameter.name} holds no dated values.")
        entries = sorted(
            (value.instant_str, value.value) for value in parameter.values_list
        )
        validated = []
        for instant_str, raw in entries:
            val = validate_non_negative(parameter.name, instant_str, raw)
            validated.append((instant_str, val))
        return validated

    spending_states = {
        name: child
        for name, child in spending_node.children.items()
        if isinstance(child, Parameter)
    }
    enrollment_states = {
        name: child
        for name, child in enrollment_node.children.items()
        if isinstance(child, Parameter)
    }
    if not spending_states or set(spending_states) != set(enrollment_states):
        raise ValueError(
            "Medicaid totals.spending and totals.enrollment must define the "
            "same non-empty set of state parameters."
        )

    state_names = sorted(spending_states)
    spending_entries = {s: parse_entries(spending_states[s]) for s in state_names}
    enrollment_entries = {s: parse_entries(enrollment_states[s]) for s in state_names}

    def missing_january_years(entries) -> list[int]:
        first_year = int(entries[0][0][:4])
        existing_jan = {int(d[:4]) for d, _ in entries if d.endswith("-01-01")}
        return [
            year
            for year in range(first_year + 1, end_year + 1)
            if year not in existing_jan
        ]

    spending_missing = {
        s: missing_january_years(spending_entries[s]) for s in state_names
    }
    enrollment_missing = {
        s: missing_january_years(enrollment_entries[s]) for s in state_names
    }

    any_spending_missing = any(spending_missing.values())
    any_enrollment_missing = any(enrollment_missing.values())

    pop_by_year: Dict[int, float] = {}
    per_enrollee_index: Dict[int, float] = {}
    if any_spending_missing or any_enrollment_missing:
        needed_years = [
            min(missing) - 1
            for missing in (*spending_missing.values(), *enrollment_missing.values())
            if missing
        ]
        min_year = min(needed_years)
        for year in range(min_year, end_year + 1):
            period = f"{year}-01-01"
            pop_by_year[year] = validate_positive(
                population.name, period, population(period)
            )

    if any_spending_missing:
        min_sp_year = min(
            min(missing) - 1 for missing in spending_missing.values() if missing
        )
        medicaid_pe_jan = explicit_january_values(medicaid_pe)
        nhe_pc_jan = explicit_january_values(nhe_pc)
        per_enrollee_index[min_sp_year] = 1.0
        for year in range(min_sp_year + 1, end_year + 1):
            if year in MEDICAID_UNWINDING_BRIDGE_YEARS:
                prev_val = validate_positive(
                    nhe_pc.name, f"{year - 1}-01-01", nhe_pc_jan.get(year - 1)
                )
                curr_val = validate_positive(
                    nhe_pc.name, f"{year}-01-01", nhe_pc_jan.get(year)
                )
            else:
                prev_val = validate_positive(
                    medicaid_pe.name,
                    f"{year - 1}-01-01",
                    medicaid_pe_jan.get(year - 1),
                )
                curr_val = validate_positive(
                    medicaid_pe.name, f"{year}-01-01", medicaid_pe_jan.get(year)
                )
            next_index = per_enrollee_index[year - 1] * (curr_val / prev_val)
            if not math.isfinite(next_index) or next_index <= 0:
                raise ValueError(
                    f"Computed Medicaid per-enrollee index overflowed in {year}: "
                    f"{next_index!r}."
                )
            per_enrollee_index[year] = next_index

    def plan_state_series(
        param: Parameter,
        entries,
        missing_years: list[int],
        with_per_enrollee: bool,
    ):
        first_year = int(entries[0][0][:4])
        by_year: Dict[int, list[tuple[str, float]]] = {}
        for d_str, val in entries:
            by_year.setdefault(int(d_str[:4]), []).append((d_str, val))

        missing_set = set(missing_years)
        future_entries = [d for d, _ in entries if d > f"{end_year}-12-31"]
        writes = []
        timeline: list[tuple[str, float]] = list(entries)
        anchor_year = first_year
        anchor_val = by_year[first_year][-1][1]

        for year in range(first_year + 1, end_year + 1):
            year_entries = by_year.get(year, [])
            jan_str = f"{year}-01-01"
            mid_year_entries = [(d, v) for d, v in year_entries if d != jan_str]

            if year in missing_set:
                factor = pop_by_year[year] / pop_by_year[anchor_year]
                if with_per_enrollee:
                    factor *= per_enrollee_index[year] / per_enrollee_index[anchor_year]
                projected = anchor_val * factor
                if not math.isfinite(projected) or projected < 0:
                    raise ValueError(
                        f"Projected {param.name} on {jan_str} must be finite and "
                        f"non-negative; got {projected!r}."
                    )
                if mid_year_entries:
                    first_mid = datetime.date.fromisoformat(mid_year_entries[0][0])
                    stop_str: Optional[str] = (
                        first_mid - datetime.timedelta(days=1)
                    ).isoformat()
                elif year == end_year:
                    if future_entries:
                        next_future = datetime.date.fromisoformat(future_entries[0])
                        stop_str = (
                            next_future - datetime.timedelta(days=1)
                        ).isoformat()
                    else:
                        stop_str = None
                else:
                    stop_str = f"{year}-12-31"
                writes.append((param, jan_str, stop_str, projected))
                timeline.append((jan_str, projected))
            else:
                jan_val = next(v for d, v in year_entries if d == jan_str)
                anchor_year = year
                anchor_val = jan_val

            if mid_year_entries:
                anchor_year = year
                anchor_val = mid_year_entries[-1][1]

        timeline.sort(key=lambda item: item[0])
        return writes, timeline

    def value_at(timeline: list[tuple[str, float]], date_str: str) -> Optional[float]:
        dates = [d for d, _ in timeline]
        idx = bisect.bisect_right(dates, date_str) - 1
        return timeline[idx][1] if idx >= 0 else None

    planned_writes = []
    end_cutoff = f"{end_year}-12-31"

    for state in state_names:
        sp_param = spending_states[state]
        en_param = enrollment_states[state]
        sp_writes, sp_timeline = plan_state_series(
            sp_param, spending_entries[state], spending_missing[state], True
        )
        en_writes, en_timeline = plan_state_series(
            en_param, enrollment_entries[state], enrollment_missing[state], False
        )

        # Validate effective spending/enrollment pair at every change date
        # through end_year (including temporary mid-year zero enrollment).
        check_dates = sorted(
            {d for d, _ in (*sp_timeline, *en_timeline) if d <= end_cutoff}
        )
        for d_str in check_dates:
            sp_val = value_at(sp_timeline, d_str)
            en_val = value_at(en_timeline, d_str)
            if sp_val is not None and en_val is not None and sp_val > 0 and en_val == 0:
                raise ValueError(
                    f"Positive Medicaid spending cannot pair with zero enrollment "
                    f"for {state} on {d_str}."
                )

        planned_writes.extend(en_writes)
        planned_writes.extend(sp_writes)

    # All states and change dates validated; commit writes atomically.
    for param, start_str, stop_str, val in planned_writes:
        if stop_str is None:
            param.update(start=instant(start_str), value=val)
        else:
            param.update(start=instant(start_str), stop=instant(stop_str), value=val)


def extend_medicaid_per_enrollee(
    parameters: ParameterNode,
    start_year: int = 2013,
    end_year: int = 2100,
) -> None:
    """Project MACPAC/MedPAC per-enrollee Medicaid benchmarks across ``start_year..end_year``.

    Scales the FY 2023 and FY 2024 MACPAC Exhibit 22 state and national
    full-benefit FYE benchmarks, the non-LTSS Medicare dual wraparound parameters, and the
    institutional LTSS benchmark across every calendar year from ``start_year``
    through ``end_year`` using the same unwinding-bridged CMS NHE medical-cost
    path as :func:`extend_medicaid_totals`:

    - Historical years through 2023 and post-PHE unwinding bridge years
      (``MEDICAID_UNWINDING_BRIDGE_YEARS``, 2024 and 2025): CMS NHE Table 1
      per capita National Health Expenditures growth (``nhe_per_capita``),
      avoiding composition distortions from PHE continuous enrollment
      (2020-2022) and unwinding (2024-2025).
    - Post-unwinding years (2026-2034 CMS NHE Table 17 projections and the
      2035-2100 Medicare Trustees long-range health spending glide):
      ``medicaid_spending_per_enrollee`` growth.

    Dimensionless ratio parameters (``aged_non_institutional_factor``,
    ``disabled_non_institutional_factor``) are
    left unchanged. All existing authored entries (including future or mid-year
    overrides) are preserved untouched, so years after the FY 2024 entry grow
    from it and years before 2023 from FY 2023; all inputs and projected values are
    validated before mutating any parameter. Callers must extend
    ``medicaid_spending_per_enrollee`` (and ``nhe_per_capita`` if bridging past
    2034) through ``max(end_year, earliest_authored_year)`` across all extended
    per-enrollee parameters first (backfilling before a future-dated anchor
    reads growth through that anchor's year).
    """
    if start_year > end_year:
        raise ValueError(
            f"start_year ({start_year}) cannot exceed end_year ({end_year})."
        )

    per_enrollee = parameters.calibration.gov.hhs.medicaid.per_enrollee
    cms = parameters.calibration.gov.hhs.cms
    medicaid_pe = cms.medicaid_spending_per_enrollee
    nhe_pc = cms.nhe_per_capita

    def explicit_january_values(parameter: Parameter) -> Dict[int, float]:
        return {
            int(value.instant_str[:4]): value.value
            for value in parameter.values_list
            if value.instant_str.endswith("-01-01")
        }

    def validate_positive(name: str, period: str, raw: object) -> float:
        if (
            raw is None
            or isinstance(raw, bool)
            or not isinstance(raw, (int, float))
            or not math.isfinite(raw)
            or raw <= 0
        ):
            raise ValueError(
                f"{name} on {period} must be positive and finite; got {raw!r}."
            )
        return float(raw)

    def validate_non_negative(name: str, period: str, raw: object) -> float:
        if (
            raw is None
            or isinstance(raw, bool)
            or not isinstance(raw, (int, float))
            or not math.isfinite(raw)
            or raw < 0
        ):
            raise ValueError(
                f"{name} on {period} must be non-negative and finite; got {raw!r}."
            )
        return float(raw)

    def parse_entries(parameter: Parameter):
        if not parameter.values_list:
            raise ValueError(f"{parameter.name} holds no dated values.")
        entries = sorted(
            (value.instant_str, value.value) for value in parameter.values_list
        )
        return [
            (instant_str, validate_non_negative(parameter.name, instant_str, raw))
            for instant_str, raw in entries
        ]

    state_group_names = (
        "child",
        "other_adult",
        "new_adult",
        "disabled",
        "aged",
        "total",
    )
    state_tables = {
        group_name: {
            state: child
            for state, child in getattr(per_enrollee, group_name).children.items()
            if isinstance(child, Parameter)
        }
        for group_name in state_group_names
    }
    reference_states = set(state_tables["total"])
    if not reference_states or any(
        set(table) != reference_states for table in state_tables.values()
    ):
        raise ValueError(
            "Medicaid per_enrollee state tables (child, other_adult, new_adult, "
            "disabled, aged, total) must define the same non-empty set of states."
        )

    dollar_params: list[Parameter] = []
    for group_name in state_group_names:
        for state in sorted(reference_states):
            dollar_params.append(state_tables[group_name][state])
    for group_name in state_group_names:
        dollar_params.append(getattr(per_enrollee.national, group_name))
    dollar_params.append(per_enrollee.medicare_dual_non_ltss.medicare_premiums)
    dollar_params.append(per_enrollee.medicare_dual_non_ltss.acute_wraparound)
    dollar_params.append(per_enrollee.institutional_ltss)
    dollar_params.append(per_enrollee.hcbs_ltss)

    parsed_entries = [(param, parse_entries(param)) for param in dollar_params]

    min_index_year = min(
        start_year,
        *(int(entries[0][0][:4]) for _, entries in parsed_entries),
    )
    max_index_year = max(
        end_year,
        *(int(entries[0][0][:4]) for _, entries in parsed_entries),
    )

    medicaid_pe_jan = explicit_january_values(medicaid_pe)
    nhe_pc_jan = explicit_january_values(nhe_pc)
    per_enrollee_index: Dict[int, float] = {min_index_year: 1.0}
    for year in range(min_index_year + 1, max_index_year + 1):
        if year <= 2023 or year in MEDICAID_UNWINDING_BRIDGE_YEARS:
            prev_val = validate_positive(
                nhe_pc.name, f"{year - 1}-01-01", nhe_pc_jan.get(year - 1)
            )
            curr_val = validate_positive(
                nhe_pc.name, f"{year}-01-01", nhe_pc_jan.get(year)
            )
        else:
            prev_val = validate_positive(
                medicaid_pe.name,
                f"{year - 1}-01-01",
                medicaid_pe_jan.get(year - 1),
            )
            curr_val = validate_positive(
                medicaid_pe.name, f"{year}-01-01", medicaid_pe_jan.get(year)
            )
        next_index = per_enrollee_index[year - 1] * (curr_val / prev_val)
        if not math.isfinite(next_index) or next_index <= 0:
            raise ValueError(
                f"Computed Medicaid per-enrollee index overflowed in {year}: "
                f"{next_index!r}."
            )
        per_enrollee_index[year] = next_index

    planned_writes = []
    for param, entries in parsed_entries:
        first_date_str, first_val = entries[0]
        first_year = int(first_date_str[:4])
        by_year: Dict[int, list[tuple[str, float]]] = {}
        for d_str, val in entries:
            by_year.setdefault(int(d_str[:4]), []).append((d_str, val))
        existing_jan = {int(d[:4]) for d, _ in entries if d.endswith("-01-01")}
        future_entries = [d for d, _ in entries if d > f"{end_year}-12-31"]

        # Back-fill years strictly before the earliest authored year.
        for year in range(start_year, min(first_year, end_year + 1)):
            projected = first_val * (
                per_enrollee_index[year] / per_enrollee_index[first_year]
            )
            if not math.isfinite(projected) or projected < 0:
                raise ValueError(
                    f"Projected {param.name} on {year}-01-01 must be finite and "
                    f"non-negative; got {projected!r}."
                )
            if year == end_year:
                # first_year > end_year: hold the final projected year up to the
                # day before the earliest authored entry so no None gap is
                # inserted before a mid-year future entry.
                first_date = datetime.date.fromisoformat(first_date_str)
                backfill_stop = (first_date - datetime.timedelta(days=1)).isoformat()
            else:
                backfill_stop = f"{year}-12-31"
            planned_writes.append((param, f"{year}-01-01", backfill_stop, projected))

        # If the earliest authored entry is mid-year and within [start_year, end_year],
        # populate its January 1st through the day before the mid-year entry.
        if start_year <= first_year <= end_year and first_year not in existing_jan:
            first_mid = datetime.date.fromisoformat(first_date_str)
            stop_str = (first_mid - datetime.timedelta(days=1)).isoformat()
            planned_writes.append((param, f"{first_year}-01-01", stop_str, first_val))

        anchor_year = first_year
        anchor_val = by_year[first_year][-1][1]
        for year in range(first_year + 1, end_year + 1):
            year_entries = by_year.get(year, [])
            jan_str = f"{year}-01-01"
            mid_year_entries = [(d, v) for d, v in year_entries if d != jan_str]

            if year not in existing_jan:
                if year >= start_year:
                    projected = anchor_val * (
                        per_enrollee_index[year] / per_enrollee_index[anchor_year]
                    )
                    if not math.isfinite(projected) or projected < 0:
                        raise ValueError(
                            f"Projected {param.name} on {jan_str} must be finite and "
                            f"non-negative; got {projected!r}."
                        )
                    if mid_year_entries:
                        first_mid = datetime.date.fromisoformat(mid_year_entries[0][0])
                        stop_str: Optional[str] = (
                            first_mid - datetime.timedelta(days=1)
                        ).isoformat()
                    elif year == end_year:
                        if future_entries:
                            next_future = datetime.date.fromisoformat(future_entries[0])
                            stop_str = (
                                next_future - datetime.timedelta(days=1)
                            ).isoformat()
                        else:
                            stop_str = None
                    else:
                        stop_str = f"{year}-12-31"
                    planned_writes.append((param, jan_str, stop_str, projected))
            else:
                jan_val = next(v for d, v in year_entries if d == jan_str)
                anchor_year = year
                anchor_val = jan_val

            if mid_year_entries:
                anchor_year = year
                anchor_val = mid_year_entries[-1][1]

    # All parameters and projected values validated; commit atomically.
    for param, start_str, stop_str, val in planned_writes:
        if stop_str is None:
            param.update(start=instant(start_str), value=val)
        else:
            param.update(start=instant(start_str), stop=instant(stop_str), value=val)


def set_all_uprating_parameters(parameters: ParameterNode) -> ParameterNode:
    """
    Extend all uprating parameters through 2100.

    This function programmatically extends various uprating factors used
    throughout the US tax and benefit system, including:
    - IRS uprating (based on Chained CPI-U)
    - SNAP uprating (October values)
    - SSA uprating (January values)
    - HHS poverty guideline uprating (January values)
    """
    END_YEAR = 2100

    # CBO's tax-year CPI projections (January values, last projection year
    # 2036) cover 12-month windows with no BLS observation. Extend them first
    # so every IRS uprating year below has a window average.
    for projection in (
        parameters.gov.bls.cpi.tax_year_projection.c_cpi_u,
        parameters.gov.bls.cpi.tax_year_projection.cpi_u,
    ):
        extend_parameter_values(
            projection,
            last_projected_year=2036,
            end_year=END_YEAR,
            period_month=1,
            period_day=1,
        )

    # IRS uprating: the 26 U.S.C. 1(f)(6)(B) C-CPI-U for the calendar year
    # before each tax year.
    IRS_UPRATING_START_YEAR = 2010
    uprating_index = parameters.gov.irs.uprating
    for year in range(IRS_UPRATING_START_YEAR, END_YEAR + 1):
        irs_cpi = get_irs_cpi(parameters, year - 1)
        uprating_index.update(period=f"year:{year}-01-01:1", value=irs_cpi)
    uprating_index.update(start=instant(f"{END_YEAR}-01-01"), value=irs_cpi)

    # SNAP uprating (October values, last projection year 2036)
    extend_parameter_values(
        parameters.gov.usda.snap.uprating,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=10,
        period_day=1,
    )

    # SSA uprating (January values, last projection year 2036)
    extend_parameter_values(
        parameters.gov.ssa.uprating,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # Social Security National Average Wage Index (January values, last
    # projection year 2034, the NAWI behind CBO's 2036 CBB). The payroll tax
    # contribution and benefit base is indexed to NAWI, so this must remain
    # available through the full long-run projection horizon.
    extend_parameter_values(
        parameters.gov.ssa.nawi,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # Social Security payroll tax cap / contribution and benefit base is
    # derived from NAWI under statute and should not be extrapolated
    # independently.
    extend_social_security_payroll_cap(
        parameters,
        last_projected_year=2036,
        end_year=END_YEAR,
    )

    extend_social_security_wage_indexed_parameters(
        parameters,
        end_year=END_YEAR,
    )

    # HHS uprating for Head Start and Early Head Start spending (January
    # values, last projection year 2036)
    extend_parameter_values(
        parameters.gov.hhs.uprating,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # HHS poverty guideline uprating (January values). Each guideline year
    # holds the prior calendar year's CPI-U (42 U.S.C. 9902(2)), so CBO's last
    # point, calendar 2036, sits at the 2037 instant.
    extend_parameter_values(
        parameters.gov.hhs.fpg_uprating,
        last_projected_year=2037,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )
    extend_mi_homestead_credit(parameters, end_year=END_YEAR)

    # CPI-U (February values, last projection year 2036). Each February
    # instant holds CBO's February 2026 calendar-year average for that year,
    # so CBO's last point, calendar 2036, sits at the 2036 instant.
    extend_parameter_values(
        parameters.gov.bls.cpi.cpi_u,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=2,
        period_day=1,
    )

    # CPI-U less food and energy (February values, last projection year
    # 2036), as for CPI-U. Non-food, non-energy expense inputs such as rent,
    # child care and tuition use this as their uprater.
    extend_parameter_values(
        parameters.gov.bls.cpi.cpi_u_less_food_and_energy,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=2,
        period_day=1,
    )

    # Arkansas uses capped positive CPI-U changes over September-August
    # windows, independently of the shared IRS chained CPI index.
    extend_ar_income_tax_uprating(parameters, end_year=END_YEAR)

    # Chained CPI-U (February values, last projection year 2036), as for CPI-U.
    extend_parameter_values(
        parameters.gov.bls.cpi.c_cpi_u,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=2,
        period_day=1,
    )

    # CPI-W (February values, last projection year 2036; quarterly
    # projections run through 2036Q4)
    extend_parameter_values(
        parameters.gov.bls.cpi.cpi_w,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=2,
        period_day=1,
    )

    # CPI-U medical care (calendar-year values, last CBO projection year
    # 2036). Long-term care insurance premium inputs use this as their
    # uprater.
    extend_parameter_values(
        parameters.gov.bls.cpi.cpi_u_medical_care,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # Washington's millionaires tax deduction uses an odd-year October
    # adjustment schedule. Must run after the CPI-W extension above so the
    # determination dates are available through the projection horizon.
    extend_wa_millionaires_standard_deduction(parameters, end_year=END_YEAR)

    # ACA benchmark premium uprating (January values, last actual 2027).
    # The published 2026 actual is 25.8% above 2025 and 2027 is a further
    # 12.5%; keep long-run growth at the 2024-2025 trend so the jumps do not
    # compound.
    extend_parameter_values(
        parameters.gov.aca.benchmark_premium_uprating,
        last_projected_year=2027,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        growth_years=(2024, 2025),
    )

    # CMS per-capita out-of-pocket medical spending (January values, last
    # projection year 2034). Health expense inputs use this as their uprater.
    # Growth glides from CMS's 2033-2034 rate to the Medicare Trustees'
    # long-range per capita health spending rates, and later years hold the
    # 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.moop_per_capita,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # CMS employer-sponsored insurance premium per enrollee (January values,
    # last projection year 2034). Employer and employee premium inputs use
    # this as their uprater. Growth glides from CMS's 2033-2034 rate to the
    # Medicare Trustees' long-range per capita health spending rates, and
    # later years hold the 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.esi_premium_per_enrollee,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # CMS direct purchase insurance premium per enrollee (January values, last
    # projection year 2034). Premiums for plans bought directly use this as
    # their uprater. Like the ESI premium, growth glides from CMS's 2033-2034
    # rate to the Medicare Trustees' long-range per capita health spending
    # rates, and later years hold the 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.direct_purchase_premium_per_enrollee,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # CMS per capita National Health Expenditures (January values, last
    # projection year 2034). Bridges 2024-2025 Medicaid medical-cost growth
    # across post-PHE unwinding without double-counting enrollment composition
    # shifts. Growth glides from CMS's 2033-2034 rate to the Medicare Trustees'
    # long-range per capita health spending rates, and later years hold the
    # 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.nhe_per_capita,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # CMS Medicaid spending per enrollee (January values, last projection year
    # 2034). Drives post-unwinding Medicaid medical-cost uprating from 2026
    # onward. Growth glides from CMS's 2033-2034 rate (4.6%) to the Medicare
    # Trustees' long-range per capita health spending rates (4.3% in 2050,
    # 4.1% in 2100), and later years hold the 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.medicaid_spending_per_enrollee,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # Separate CHIP spending and cost-sharing offsets grow at fixed enrollment.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.chip_spending_per_enrollee,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    )

    # State Medicaid spending and enrollment totals (authored through FY2024).
    # Extend post-2024 enrollment with CBO population growth and spending with
    # unwinding-bridged CMS NHE per-enrollee growth times population growth so
    # both single-household and dataset per-enrollee Medicaid costs grow at the
    # same medical-cost path through 2100.
    extend_medicaid_totals(parameters, end_year=END_YEAR)

    # State and national MACPAC FY 2023 and FY 2024 per-enrollee Medicaid
    # benchmarks and MedPAC-MACPAC non-LTSS dual wraparound / institutional LTSS
    # anchors.
    # Projected across 2013-2100 using the same unwinding-bridged CMS NHE
    # per-enrollee medical-cost path.
    extend_medicaid_per_enrollee(parameters, start_year=2013, end_year=END_YEAR)

    # ACA applicable percentage tables (26 U.S.C. 36B(b)(3)(A)(ii), Rev. Proc.
    # 2014-37 sections 3-4, 90 FR 27074, Rev. Proc. 2026-26 section 2). Years
    # after the last IRS-published table (2027) are indexed by CMS NHE Table 17
    # (PHI excluding Medigap per enrollee) over Table 1 (GDP per capita)
    # through 2035, then glide to the 2026 Medicare Trustees' long-range excess
    # health cost growth through 2100.
    extend_aca_required_contribution_percentage(parameters, end_year=END_YEAR)

    # Medicare Part B standard monthly premium (January values, last Trustees
    # projection year 2035). Reported Part B premium inputs use this as their
    # uprater. The Secretary of Health and Human Services sets the standard
    # premium to cover about 25 percent of average expenditures for
    # beneficiaries aged 65 and over (42 U.S.C. 1395r(a); 2026 Medicare
    # Trustees Report, file page 97), so growth glides from the 2034-2035 rate
    # to the Trustees' long-range growth in Part B spending per enrollee, and
    # later years hold the 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.cms.medicare_part_b_premium_per_enrollee,
        last_projected_year=2035,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        long_range_growth=MEDICARE_PART_B_PER_ENROLLEE_LONG_RANGE_GROWTH,
    )

    # Medicare Part A standard premium and inpatient hospital deductible, and
    # Part D base beneficiary premium (January values, last Trustees
    # projection year 2035). The Part A premiums, the deductible and the Part
    # D income-related adjustment amounts are computed from them below.
    for medicare_series in (
        parameters.calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee,
        parameters.calibration.gov.hhs.cms.medicare_part_a_deductible,
        parameters.calibration.gov.hhs.cms.medicare_part_d_base_beneficiary_premium_per_enrollee,
    ):
        extend_parameter_values(
            medicare_series,
            last_projected_year=2035,
            end_year=END_YEAR,
            period_month=1,
            period_day=1,
        )

    # Medicare Part A full and reduced premiums follow the Trustees' projected
    # standard premium extended above, with the reduced premium 45 percent
    # below the full one (42 U.S.C. 1395i-2(d)).
    extend_medicare_part_a_premiums(parameters, end_year=END_YEAR)

    # The Medicare Part A deductible follows the Trustees' projected
    # deductible extended above, rounded to $4 with midpoints rounded up
    # (42 U.S.C. 1395e(b)(1)).
    extend_medicare_part_a_deductible(parameters, end_year=END_YEAR)

    # Medicare IRMAA income thresholds follow 42 U.S.C. 1395r(i)(5)'s CPI-U
    # schedule (12 months ending August), computed from the statutory
    # amounts. Must run after the CPI-U extension above.
    extend_medicare_irmaa_thresholds(parameters, end_year=END_YEAR)

    # Medicare Part D income-related adjustment amounts follow 42 U.S.C.
    # 1395w-113(a)(7)(B) applied to the base beneficiary premium extended
    # above.
    extend_medicare_part_d_irmaa_amounts(parameters, end_year=END_YEAR)

    # Gross Social Security benefit inputs should age with gross Social
    # Security benefits, not taxable Social Security income.
    extend_parameter_values(
        parameters.calibration.gov.cbo.social_security,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # Unemployment compensation inputs age with CBO's unemployment
    # compensation outlays, which anchor the SOI series past its last total.
    extend_parameter_values(
        parameters.calibration.gov.cbo.unemployment_compensation,
        last_projected_year=2036,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # CMS Medicare spending per enrollee (January values, last projection
    # year 2034), which Medicare cost variables read directly. Sequestration
    # cuts Medicare expenditures 2 percent through August 31, 2033 (2026
    # Medicare Trustees Report, file page 209); its end lifts 2033 and 2034
    # growth, and the Trustees' per-beneficiary growth falls from 6.6
    # percent in 2034 to 5.4 percent in 2035 (Table V.D1, file page 210).
    # So growth glides from the 2031-2032 rate in 2034 to the Trustees'
    # long-range growth in Medicare spending per enrollee, and later years hold
    # the 2100 value.
    extend_parameter_values(
        parameters.calibration.gov.hhs.medicare.per_capita_cost,
        last_projected_year=2034,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
        growth_years=(2031, 2032),
        long_range_growth=MEDICARE_PER_ENROLLEE_LONG_RANGE_GROWTH,
    )

    # Medicare Part D premiums per Part D enrollee (January values, last
    # projection year 2035), which medicare_cost reads directly. Each year
    # from 2036 to 2100 grows at the 2034-2035 rate, near the Trustees' 3.1
    # percent growth in Part D cost per beneficiary in 2035 (Table V.D1, file
    # page 210); later years hold the 2100 value. The Part D enrollment share
    # needs no extension: the Trustees project enrollment through 2100.
    extend_parameter_values(
        parameters.calibration.gov.hhs.medicare.part_d.premiums_per_enrollee,
        last_projected_year=2035,
        end_year=END_YEAR,
        period_month=1,
        period_day=1,
    )

    # CBO income-by-source aggregates are used directly and as anchors for
    # SOI-based income upraters. Extending them in the baseline path keeps
    # long-run nominal data aging independent of scenario-specific reforms.
    for parameter_name in LONG_RUN_CBO_INCOME_BY_SOURCE_PARAMETERS:
        extend_parameter_values(
            getattr(parameters.calibration.gov.cbo.income_by_source, parameter_name),
            last_projected_year=2036,
            end_year=END_YEAR,
            period_month=1,
            period_day=1,
        )

    # The Oregon Kids' Credit index under ORS 315.273(5) (unchained CPI-U
    # over a 2022 Q2 base), which the credit amount and phase-out start
    # follow from their statutory bases in base mode. Must run after the
    # tax-year CPI projection extension above so projected windows are
    # available.
    set_or_ctc_cpi(parameters, end_year=END_YEAR)

    # Independent state schedules use unchained NSA observations and keep
    # published anchors; future monthly NSA values are explicitly forecasts.
    extend_nsa_cpi_u_projections(parameters)
    extend_vt_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_wi_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_nm_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_ri_property_tax_relief(parameters, end_year=END_YEAR)

    # Louisiana's standard deduction and age-65 retirement income exemption
    # follow R.S. 47:294(B) and 47:44.1(A): the prior year's amount times the
    # prior calendar year's CPI-U increase. Must run after the CPI-U extension
    # above so projected Decembers are available.
    extend_la_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)

    # Medicaid long-term care home equity limits, CMS's rounded CPI-U method
    extend_medicaid_home_equity_limits(parameters, end_year=END_YEAR)

    # Part D low-income subsidy resource limits, raised by the unrounded
    # September-to-September CPI-U change under 42 U.S.C.
    # 1395w-114(a)(3)(E)(i). Must run after the CPI-U extension above so
    # projected Septembers are available.
    extend_part_d_lis_resource_limits(parameters, end_year=END_YEAR)

    # MSP uses the same September CPI-U adjustment on its own limits
    # under 42 U.S.C. 1396d(p)(1)(C) and 1395w-114(a)(3)(D).
    extend_medicare_resource_limits(
        parameters.gov.hhs.medicare.savings_programs.eligibility.asset,
        parameters.gov.bls.cpi,
        end_year=END_YEAR,
    )

    # Federal Medicaid CSRA bounds and MMMNA maximum use cumulative CPI-U
    # since September 1988, rather than chaining annual rounded changes.
    extend_medicaid_spousal_impoverishment_standards(parameters, end_year=END_YEAR)

    # The 26 U.S.C. 1(f)(3) index, which the limits on a dependent's standard
    # deduction (63(c)(4), 1987 and 1997 bases) and the educator expense cap
    # (62(d)(3), 2014 base) follow from their statutory bases in base mode.
    # Must run after the tax-year CPI projection extension above so
    # projected windows are available.
    set_irs_c_cpi_u_index(parameters, end_year=END_YEAR)

    # The 26 U.S.C. 223(g) index (12 months ending March 31), which the HSA
    # contribution limits follow from the statutory $2,250 and $4,500 and the
    # 1997 base year. Must run after the Chained CPI-U and CPI-U extensions
    # above so projected windows are available.
    set_hsa_c_cpi_u_index(parameters, end_year=END_YEAR)

    # The 26 U.S.C. 213(d)(10)(B) medical care index, which the long-term
    # care premium limits follow from their 1997 amounts. Must run after the
    # CPI-U medical care extension above.
    set_medical_care_c_cpi_u_index(parameters, end_year=END_YEAR)

    # The NYC income tax elimination credit index under Tax Law
    # § 1310(h)(1)(B)(iii) (CPI-U for the 12 months ending August 31 over the
    # 2024 index), which the thresholds follow from the statutory 2025
    # amounts. Must run after the tax-year CPI projection extension above so
    # projected windows are available.
    set_nyc_income_tax_elimination_credit_cpi(parameters, end_year=END_YEAR)

    set_ny_itemized_phase_out_cpi(parameters, end_year=END_YEAR)

    # The Utah taxpayer credit index under Utah Code 59-10-1018(5)(d) and
    # (6)(c) (the 26 U.S.C. 1(f)(4)-(5) CPI-U for the 12 months ending August
    # 31 over the calendar year 2020 index), which the personal exemption and
    # phase-out thresholds follow from their statutory amounts. Must run after
    # the tax-year CPI projection extension above so projected windows are
    # available.
    set_ut_taxpayer_credit_cpi(parameters, end_year=END_YEAR)

    # The Montana tuition subtraction index under MCA 15-30-2120(11) (CPI-U
    # for June of the previous tax year over June 2024), which the caps follow
    # from their 2025 amounts in base mode. Must run after the CPI-U extension
    # above so projected Junes are available.
    set_mt_tuition_subtraction_cpi(parameters, end_year=END_YEAR)

    return parameters
