"""Unified script to extend all uprating factors through 2100."""

import math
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
    # D income-related adjustment amounts are calculated parameters that read
    # them.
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
    extend_nm_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)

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
