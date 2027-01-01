"""State amounts that their uprating metadata can't state.

Each function calculates one parameter's values for the years after its last
law value, with the rounding and timing its statute sets.
"""

from __future__ import annotations

import math
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import TYPE_CHECKING

from policyengine_core.periods import MONTH, instant

from policyengine_us.parameter_calculations._inputs import InputSeries, january
from policyengine_us.parameters.uprating_extensions import (
    get_projected_cpi_u_for_month,
)

if TYPE_CHECKING:
    from policyengine_core.parameters.calculated import CalculationInputs

    from policyengine_us.parameter_calculations._inputs import DatedEntry

CPI_U = "gov.bls.cpi.cpi_u"
CPI_U_NSA_DECEMBER = "gov.bls.cpi.cpi_u_nsa_december"
CPI_W = "gov.bls.cpi.cpi_w"
SEPTEMBER_CPI_U = "gov.bls.cpi.cpi_u_nsa_september_spliced"
MONTHS_IN_YEAR = 12

# Arkansas

AR_INCOME_TAX_INDEX = "gov.states.ar.tax.income.uprating"
# PolicyEngine selects 2026 as the first adjustment year under
# us-ar:first-indexed-year-after-act-1-2026. Neither (a)(5) nor (d) names it.
# DFA indexed newly enacted tables in its 2022-2024 cards, but lists unindexed
# bounds in its withholding formula effective January 2026, before the
# adjustment's August 2026 CPI window ends. DFA's 2026 card indexes Act 1's
# tables for 2026 too.
AR_FIRST_INDEXED_YEAR = 2026


def arkansas_cpi(cpi_u: InputSeries, calendar_year: int) -> float:
    """Average unchained CPI-U for the twelve months ending August 31.

    A.C.A. 26-51-201(d)(2), Act 1459 of 2013, section 2, PDF page 3.
    For calendar year T this includes September T-1 through August T.
    """
    start = instant(f"{calendar_year - 1}-09-01")
    return (
        sum(cpi_u(start.offset(month, MONTH)) for month in range(MONTHS_IN_YEAR))
        / MONTHS_IN_YEAR
    )


def arkansas_income_tax_index(inputs: CalculationInputs) -> dict[str, float]:
    """Arkansas's income tax index: 1 before ``AR_FIRST_INDEXED_YEAR``, then
    compounding each year's cost-of-living adjustment.

    A.C.A. 26-51-201(d)(2), as amended by Act 1459 of 2013, section 2: the
    adjustment is the percentage, if any, by which the CPI for the current
    calendar year exceeds the CPI for the preceding one, capped at the
    uprating cap. Each calendar year's CPI is the average for the twelve
    months ending August 31 of that year, so tax year Y compares September
    Y-1 through August Y with September Y-2 through August Y-1. DFA's
    2018-2021 cards follow this window (see test_ar_income_tax_indexing.py).
    The index compounds from its last law value, from the year after the
    later of that value's year and the year before ``AR_FIRST_INDEXED_YEAR``.
    Values run to the year of CPI-U's last value. The cap is a copy in
    ``arguments.uprating_cap``.
    """
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    cap = InputSeries.of_copy(inputs, "uprating_cap")
    own = InputSeries.own(inputs)
    start_year = max(AR_FIRST_INDEXED_YEAR - 1, own.last_year)
    index = own.last_entry.value
    values = {}
    for year in range(start_year + 1, cpi_u.last_year + 1):
        index = index * (1 + arkansas_cost_of_living_adjustment(cpi_u, cap, year))
        values[january(year)] = index
    return values


def arkansas_cost_of_living_adjustment(
    cpi_u: InputSeries, cap: InputSeries, year: int
) -> float:
    """The increase, if any, of calendar ``year``'s Arkansas CPI
    (``arkansas_cpi``) over the year before's, capped at ``cap`` for the
    year."""
    increase = arkansas_cpi(cpi_u, year) / arkansas_cpi(cpi_u, year - 1) - 1
    return min(cap(january(year)), max(increase, 0))


def round_arkansas_bound(amount: float, interval: float) -> float:
    """Round to the nearest ``interval``, with an exact half rounded down.

    26-51-201(d)(1) rounds to the nearest $100 and names no rule for an
    exact $50. DFA rounded both observed ties down: the 2022 card's $5,100
    ($5,000 x 1.03 = $5,150) and the 2024 card's $25,700 ($25,000 x 1.03 =
    $25,750). Rounding to 1e-6 units first keeps floating-point error in the
    product from breaking a tie. Uprating metadata can't round a half down,
    so this function rounds the bounds.
    """
    return math.ceil(round(amount / interval - 0.5, 6)) * interval


def arkansas_bracket_bound(inputs: CalculationInputs) -> dict[str, float]:
    """An Arkansas income tax bracket bound from ``AR_FIRST_INDEXED_YEAR`` on.

    Each year adjusts the bound before it by the year's growth in the
    Arkansas income tax index (``arkansas_income_tax_index``), the capped
    cost-of-living adjustment, and rounds again to ``arguments.interval``.
    The adjustments start from the parameter's last law value: the statutory
    bound, which its file dates the year before the first adjustment, or a
    bound DFA published for a later year.
    """
    index = InputSeries.of_input(inputs, AR_INCOME_TAX_INDEX)
    interval = inputs.arguments["interval"]
    own = InputSeries.own(inputs)
    start_year = max(AR_FIRST_INDEXED_YEAR - 1, own.last_year)
    bound = own.last_entry.value
    values = {}
    for year in range(start_year + 1, index.last_year + 1):
        growth = index(january(year)) / index(january(year - 1))
        bound = round_arkansas_bound(bound * growth, interval)
        values[january(year)] = bound
    return values


# Louisiana


def louisiana_cpi_u_percentage_increase(
    december: InputSeries, cpi_u: InputSeries, year: int
) -> float:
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

    BLS reports the change from the not seasonally adjusted index, so the
    published Decembers are used when both years have one. Otherwise both
    Decembers come from the model's CPI-U series through
    ``get_projected_cpi_u_for_month``. CBO supplies annual averages for
    projected months, so those months have no seasonal pattern.
    """
    published = {int(entry.instant_str[:4]) for entry in december.values_list}
    if {year - 1, year} <= published:
        current = december(f"{year}-12-01")
        prior = december(f"{year - 1}-12-01")
    else:
        current = get_projected_cpi_u_for_month(cpi_u, instant(f"{year}-12-01"))
        prior = get_projected_cpi_u_for_month(cpi_u, instant(f"{year - 1}-12-01"))
    change = 100 * (Decimal(repr(current)) / Decimal(repr(prior)) - 1)
    percentage = change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return float(max(percentage, 0))


def adjust_louisiana_amount(prior_amount: float, percentage: float) -> float:
    """``prior_amount`` adjusted by ``percentage`` percent, rounded to the
    nearest dollar with half dollars rounded up.

    RIB 26-019 gives $12,500 x 1.027 = $12,837.50 as $12,838. The arithmetic
    is decimal because in binary floating point 12,500 x 1.027 is just below
    12,837.5 and would round down.
    """
    adjusted = Decimal(str(prior_amount)) * (100 + Decimal(str(percentage))) / 100
    return float(adjusted.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def louisiana_cpi_u_indexed_amount(inputs: CalculationInputs) -> dict[str, float]:
    """The Louisiana single standard deduction (R.S. 47:294(A)(1)) or age-65
    retirement income exemption (R.S. 47:44.1(A)) after LDR's last published
    amount.

    Each year's amount is the year before's adjusted by the CPI-U percentage
    increase of the calendar year before
    (``louisiana_cpi_u_percentage_increase``), rounded to the nearest dollar
    with half dollars rounded up (``adjust_louisiana_amount``). Values run to
    the year of CPI-U's last value.
    """
    december = InputSeries.of_input(inputs, CPI_U_NSA_DECEMBER)
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    return louisiana_adjusted_amounts(
        december, cpi_u, InputSeries.own(inputs).last_entry
    )


def louisiana_adjusted_amounts(
    december: InputSeries, cpi_u: InputSeries, last: DatedEntry
) -> dict[str, float]:
    """The amounts after ``last``, a last law value, each the year before's
    adjusted as ``louisiana_cpi_u_indexed_amount`` describes, by date."""
    amount = last.value
    values = {}
    for year in range(int(last.instant_str[:4]) + 1, cpi_u.last_year + 1):
        percentage = louisiana_cpi_u_percentage_increase(december, cpi_u, year - 1)
        amount = adjust_louisiana_amount(amount, percentage)
        values[january(year)] = amount
    return values


def louisiana_multiple_of_single_deduction(
    inputs: CalculationInputs,
) -> dict[str, float]:
    """A Louisiana standard deduction that is a multiple of the single one.

    R.S. 47:294(A)(2) sets the joint, head of household and surviving spouse
    deduction at 200 percent of the single amount, so it doubles the rounded
    single amount rather than being adjusted on its own. The married
    separate amount is the single amount. ``arguments.share_of_single`` is
    the multiple. The single amount is a copy in ``arguments.single``, adjusted
    after its last law value as ``louisiana_cpi_u_indexed_amount`` adjusts it.
    """
    copy = InputSeries.of_copy(inputs, "single")
    december = InputSeries.of_input(inputs, CPI_U_NSA_DECEMBER)
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    single = InputSeries.of_values(
        copy.name,
        {
            **{entry.instant_str: entry.value for entry in copy.values_list},
            **louisiana_adjusted_amounts(december, cpi_u, copy.last_entry),
        },
    )
    share = inputs.arguments["share_of_single"]
    own = InputSeries.own(inputs)
    return {
        january(year): share * single(january(year))
        for year in range(own.last_year + 1, single.last_year + 1)
    }


# Michigan


def michigan_household_resources_limit(
    inputs: CalculationInputs,
) -> dict[str, float]:
    """The household resources limit of Michigan's homestead property tax
    credit, MCL 206.520.

    Table B's limit is the upper end of the last band with a positive credit
    under the phase-out in MCL 206.520(8): the reduction's start plus the
    number of whole increments before the reduction reaches 100 percent.
    Values run to the year of the reduction start's last value. The start,
    rate and increment are copies in ``arguments``.
    """
    start = InputSeries.of_copy(inputs, "reduction_start")
    rate = InputSeries.of_copy(inputs, "reduction_rate")
    increment = InputSeries.of_copy(inputs, "reduction_increment")
    own = InputSeries.own(inputs)
    values = {}
    for year in range(own.last_year + 1, start.last_year + 1):
        date = january(year)
        last_positive_step = math.ceil(1 / Decimal(str(rate(date)))) - 1
        values[date] = start(date) + last_positive_step * increment(date)
    return values


# New Mexico

NM_CHILD_CREDIT_TABLE_YEAR = 2023
NM_CHILD_CREDIT_LAST_ADJUSTED_YEAR = 2031


def new_mexico_child_credit_amount(inputs: CalculationInputs) -> dict[str, int]:
    """A New Mexico child income tax credit amount, NMSA 7-2-18.34(D), for the
    years after its last law value, up to 2031.

    Each year's amount is the 2023 table's amount times September CPI-U over
    September 2022 (the September index's values for the year and for 2023),
    rounded down to the whole dollar, and never below the year before's. The
    statute adjusts the amounts for tax years up to 2031, so later years keep
    2031's. The arithmetic is exact: each number counts as the decimal it
    prints as. Values run to the earlier of 2031 and the year of the index's
    last value.
    """
    index = InputSeries.of_input(inputs, SEPTEMBER_CPI_U)
    own = InputSeries.own(inputs)
    table_amount = Fraction(repr(own(january(NM_CHILD_CREDIT_TABLE_YEAR))))
    table_level = Fraction(repr(index(january(NM_CHILD_CREDIT_TABLE_YEAR))))
    amount = own.last_entry.value
    values = {}
    last_year = min(NM_CHILD_CREDIT_LAST_ADJUSTED_YEAR, index.last_year)
    for year in range(own.last_year + 1, last_year + 1):
        level = Fraction(repr(index(january(year))))
        amount = max(amount, math.floor(table_amount * level / table_level))
        values[january(year)] = amount
    return values


# Rhode Island

RI_PROPERTY_TAX_FIRST_INDEXED_YEAR = 2023


def rhode_island_property_tax_relief_amount(
    inputs: CalculationInputs,
) -> dict[str, int]:
    """A Rhode Island property tax relief amount, R.I. Gen. Laws 44-33-9(1)-(2),
    from 2023 on.

    Each year's amount is the year before's increased by the September
    12-month change in CPI-U, as BLS publishes it to one decimal place, and
    rounded up to the next multiple of $5. A fall in the index is not an
    increase. Core's interior bracket thresholds start one dollar after the
    statutory inclusive endpoints, so ``arguments.offset`` (1 for those, 0
    otherwise) comes off before the adjustment and goes back on after it.
    The increases start from the parameter's last law value, from the year
    after the later of 2022 and that value's year. Values run to the year of
    CPI-U's last value.
    """
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    offset = inputs.arguments["offset"]
    own = InputSeries.own(inputs)
    start_year = max(RI_PROPERTY_TAX_FIRST_INDEXED_YEAR - 1, own.last_year)
    amount = own.last_entry.value
    prior_cpi = Decimal(
        str(get_projected_cpi_u_for_month(cpi_u, instant(f"{start_year - 1}-09-01")))
    )
    values = {}
    for year in range(start_year + 1, cpi_u.last_year + 1):
        september = instant(f"{year - 1}-09-01")
        current_cpi = Decimal(str(get_projected_cpi_u_for_month(cpi_u, september)))
        # BLS publishes the September 12-month change to one decimal place.
        change = (100 * (current_cpi / prior_cpi - 1)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
        multiplier = 1 + max(change, Decimal(0)) / 100
        rounded = ((Decimal(str(amount)) - offset) * multiplier / 5).to_integral_value(
            rounding=ROUND_CEILING
        ) * 5
        amount = int(rounded) + offset
        values[january(year)] = amount
        prior_cpi = current_cpi
    return values


# Washington

WA_FIRST_ADJUSTMENT_YEAR = 2029
WA_ROUNDING_INTERVAL = 1_000


def washington_millionaires_standard_deduction(
    inputs: CalculationInputs,
) -> dict[str, float]:
    """Washington's millionaires tax standard deduction after 2029.

    ESSB 6346, section 316, adjusts the deduction each odd-numbered October,
    beginning in 2029, using the latest CPI-W available on October 1 and its
    value 12 months earlier. The result is rounded to the nearest $1,000,
    cannot decrease, and applies in the following tax year. The first
    adjustment calculated is the first that applies after the parameter's
    last law value, and it increases that value.
    Adjustments run to the year before CPI-W's last value.
    """
    cpi_w = InputSeries.of_input(inputs, CPI_W)
    own = InputSeries.own(inputs)
    amount = None
    values = {}
    for adjustment_year in range(WA_FIRST_ADJUSTMENT_YEAR, cpi_w.last_year, 2):
        if adjustment_year + 1 <= own.last_year:
            # A law value applies in that year or later.
            continue
        if amount is None:
            amount = own.last_entry.value
        determination_date = instant(f"{adjustment_year}-10-01")
        latest_cpi_instant = max(
            instant(entry.instant_str)
            for entry in cpi_w.values_list
            if instant(entry.instant_str) <= determination_date
        )
        prior_cpi_instant = latest_cpi_instant.offset(-1, "year")
        inflation_factor = cpi_w(latest_cpi_instant) / cpi_w(prior_cpi_instant)
        proposed_amount = (
            round(amount * inflation_factor / WA_ROUNDING_INTERVAL)
            * WA_ROUNDING_INTERVAL
        )
        amount = max(amount, proposed_amount)
        values[january(adjustment_year + 1)] = float(amount)
    return values


# Wisconsin


def wisconsin_head_of_household_crossover(
    inputs: CalculationInputs,
) -> dict[str, float]:
    """Where Wisconsin's head of household standard deduction phase-out
    reaches the single one's, Wis. Stat. 71.05(22)(c).

    From there the head of household deduction phases out at the single
    rate. The threshold is the single phase-out start plus the difference
    between the two maximum deductions over the difference between the two
    phase-out rates, rounded to the nearest dollar. Values run to the year of
    the single maximum's last value. Each amount is a copy in ``arguments``.
    """
    single_max = InputSeries.of_copy(inputs, "single_maximum")
    head_max = InputSeries.of_copy(inputs, "head_of_household_maximum")
    single_rate = InputSeries.of_copy(inputs, "single_phase_out_rate")
    head_rate = InputSeries.of_copy(inputs, "head_of_household_phase_out_rate")
    single_start = InputSeries.of_copy(inputs, "single_phase_out_start")
    own = InputSeries.own(inputs)
    values = {}
    for year in range(own.last_year + 1, single_max.last_year + 1):
        date = january(year)
        difference = head_max(date) - single_max(date)
        rate_difference = head_rate(date) - single_rate(date)
        value = single_start(date) + difference / rate_difference
        values[date] = float(math.floor(value + 0.5))
    return values
