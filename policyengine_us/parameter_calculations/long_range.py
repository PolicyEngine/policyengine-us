"""Series that the model projects past the last year its sources project.

``grow_at_last_rate`` continues a forecast series from its last projected
year through ``end_year``, at the growth between two of its projected years
or along long-range rates that start there. ``nsa_cpi_u_months`` continues
the unchained, not seasonally adjusted CPI-U after its last observation with
CBO's calendar-year CPI-U points. Each is the ``calculated`` function of the
files that name it.
"""

import math
from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Callable, Mapping

from policyengine_core.parameters.calculated import CalculationInputs


# Long-range annual growth rates from the 2026 Medicare Trustees Report
# (transmitted 2026-06-09, sha256
# ffa56b9137006872300b0346149eae1613d09a172b6ba118aad48e66dfc48fa8), as
# {year: rate} knots for the `long_range_growth` argument of grow_at_last_rate. The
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


# The long-range rates a file can name in ``long_range_growth``.
LONG_RANGE_GROWTH = MappingProxyType(
    {
        "health_spending_per_capita": HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
        "medicare_per_enrollee": MEDICARE_PER_ENROLLEE_LONG_RANGE_GROWTH,
        "medicare_part_b_per_enrollee": MEDICARE_PART_B_PER_ENROLLEE_LONG_RANGE_GROWTH,
    }
)


def _law_value_on(inputs: CalculationInputs, date: str) -> float | None:
    """The parameter's own law value in effect on ``date``."""
    return next(
        (entry.value for entry in inputs.own_values if entry.date <= date), None
    )


def extend_at_last_rate(
    value_on: Callable[[str], float | None],
    name: str,
    last_projected_year: int,
    end_year: int,
    month: int = 1,
    day: int = 1,
    growth_years: tuple[int, int] | None = None,
    long_range_growth: Mapping[int, float] | None = None,
) -> dict[str, float]:
    """The values of a series from ``last_projected_year + 1`` through
    ``end_year``, on the series' ``month`` and ``day``.

    ``value_on(date)`` gives the series' value on a date, and ``name`` names
    it in errors. The short-range rate is the growth between ``growth_years``
    (by default the last two projected years). It repeats in every year or,
    given ``long_range_growth`` ({year: annual growth rate} knots), glides
    from it through the knots (``long_range_growth_rate``).

    Pass ``growth_years``, an (earlier, later) pair of consecutive years no
    later than ``last_projected_year``, when the last projected value holds a
    one-off change in level that shouldn't compound in later years. Each
    year's value is the year before's times the year's growth factor, as the
    model has always computed it, so the values are the same to the last
    bit; core's ``grow_at_own_rate`` raises the factor to a power instead.
    """
    date_format = f"-{month:02d}-{day:02d}"
    earlier_year, later_year = growth_years or (
        last_projected_year - 1,
        last_projected_year,
    )
    if later_year != earlier_year + 1 or later_year > last_projected_year:
        raise ValueError(
            "growth_years must name consecutive years ending no later than "
            f"{last_projected_year}; got {[earlier_year, later_year]}."
        )
    earlier_date = f"{earlier_year}{date_format}"
    earlier_value = value_on(earlier_date)
    if earlier_value == 0:
        raise ValueError(
            f"{name} value on {earlier_date} is zero and cannot be used "
            "to measure growth."
        )
    growth_rate = value_on(f"{later_year}{date_format}") / earlier_value

    values = {}
    previous_value = value_on(f"{last_projected_year}{date_format}")
    for year in range(last_projected_year + 1, end_year + 1):
        if long_range_growth is None:
            previous_value = previous_value * growth_rate
        else:
            previous_value = previous_value * (
                1
                + long_range_growth_rate(
                    year, last_projected_year, growth_rate - 1, long_range_growth
                )
            )
        values[f"{year}{date_format}"] = previous_value
    return values


def grow_at_last_rate(inputs: CalculationInputs) -> dict[str, float]:
    """Continue a series from its last projected year through ``end_year``.

    The arguments are ``last_projected_year``, ``end_year``, the ``month``
    and ``day`` of the series' dated values (1 January by default),
    ``growth_years`` and ``long_range_growth``, which names one of
    ``LONG_RANGE_GROWTH`` (``extend_at_last_rate``). The series grows from
    its own law values, and the value for ``end_year`` holds after it.
    """
    arguments = inputs.arguments
    growth_years = arguments.get("growth_years")
    return extend_at_last_rate(
        lambda date: _law_value_on(inputs, date),
        inputs.path,
        arguments["last_projected_year"],
        arguments["end_year"],
        month=arguments.get("month", 1),
        day=arguments.get("day", 1),
        growth_years=tuple(growth_years) if growth_years else None,
        long_range_growth=(
            LONG_RANGE_GROWTH[arguments["long_range_growth"]]
            if "long_range_growth" in arguments
            else None
        ),
    )


def nsa_cpi_u_months(inputs: CalculationInputs) -> dict[str, float]:
    """Continue the unchained NSA CPI-U with CBO's calendar-year CPI-U points.

    BLS CUUR0000SA0 observations take precedence. After the last observation,
    the series takes each of CPI-U's February points, CBO's calendar-year
    averages and their projection past CBO's last year, as a proxy for future
    months; CBO does not forecast individual months. These points are
    forecasts, not BLS observations. Vermont uses the separate CBO tax-year
    averages instead.
    """
    last_observation = max(entry.date for entry in inputs.own_values)
    return {
        entry.date: entry.value
        for entry in sorted(
            inputs.input_values("gov.bls.cpi.cpi_u"), key=lambda entry: entry.date
        )
        if entry.date > last_observation and entry.date.endswith("-02-01")
    }
