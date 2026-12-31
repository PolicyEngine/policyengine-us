"""Medicare and Medicaid amounts that their uprating metadata can't state.

Each function calculates one parameter's values for the years after its last
law value. The rounding each statute sets stays here, with the statute.
"""

from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import TYPE_CHECKING

from policyengine_core.periods import instant

from policyengine_us.parameter_calculations._inputs import InputSeries, january
from policyengine_us.parameters.uprating_extensions import (
    HEALTH_SPENDING_PER_CAPITA_LONG_RANGE_GROWTH,
    get_average_for_12_months_ending_august,
    get_projected_cpi_u_for_month,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from policyengine_core.parameters.calculated import CalculationInputs

CPI_U = "gov.bls.cpi.cpi_u"
TAX_YEAR_CPI_U = "gov.bls.cpi.tax_year_projection.cpi_u"
CPI_U_NSA_SEPTEMBER = "gov.bls.cpi.cpi_u_nsa_september"


def round_half_up(value: float, interval: float) -> float:
    """Round ``value`` to the nearest multiple of ``interval``, sending an
    amount midway between two multiples to the higher one, as 42 U.S.C.
    1395i-2(d)(2) does for the Part A premium."""
    step = Decimal(repr(interval))
    return float(
        (Decimal(repr(value)) / step).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        * step
    )


def _years_after_law(inputs: CalculationInputs, last_year: int) -> range:
    """The years after the parameter's last law value, up to ``last_year``."""
    own = InputSeries.own(inputs)
    return range(own.last_year + 1, last_year + 1)


# 42 U.S.C. 1395i-2(d)(4): an individual with 30 to 39 quarters of coverage
# pays the Part A premium reduced by 45 percent.
MEDICARE_PART_A_REDUCED_PREMIUM_SHARE = 0.55
PART_A_FULL_PREMIUM = "gov.hhs.medicare.part_a.full_premium"


def part_a_reduced_premium(inputs: CalculationInputs) -> dict[str, float]:
    """The Medicare Part A reduced monthly premium.

    The full premium less 45 percent (42 U.S.C. 1395i-2(d)(4)), rounded to
    the nearest dollar with 50-cent amounts rounded up (1395i-2(d)(2)). CMS's
    published reduced premiums follow that rule in every year from 2015 to
    2026.
    """
    full = InputSeries.of_input(inputs, PART_A_FULL_PREMIUM)
    return {
        january(year): round_half_up(
            MEDICARE_PART_A_REDUCED_PREMIUM_SHARE * full(january(year)), 1
        )
        for year in _years_after_law(inputs, full.last_year)
    }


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
MEDICARE_IRMAA_APPLICABLE_PERCENTAGES = MappingProxyType(
    {
        "single": (0.35, 0.50, 0.65, 0.80, 0.85),
        "joint": (0.35, 0.50, 0.65, 0.80, 0.85),
        "head_of_household": (0.35, 0.50, 0.65, 0.80, 0.85),
        "surviving_spouse": (0.35, 0.50, 0.65, 0.80, 0.85),
        "separate": (0.80, 0.85),
    }
)
# The path of a bracket's component in an IRMAA scale, such as
# gov.hhs.medicare.part_b.irmaa.single[2].threshold.
_IRMAA_BRACKET = re.compile(r"\.irmaa\.(?P<status>\w+)\[(?P<bracket>\d+)\]\.\w+$")


def _irmaa_scale_and_bracket(path: str) -> tuple[str, int]:
    match = _IRMAA_BRACKET.search(path)
    if match is None or match["status"] not in MEDICARE_IRMAA_APPLICABLE_PERCENTAGES:
        raise ValueError(f"{path} is not a bracket of a Medicare IRMAA scale.")
    return match["status"], int(match["bracket"])


def _round_medicare_irmaa_amount(amount: float) -> float:
    """Round an adjusted dollar amount to the nearest multiple of $1,000.

    42 U.S.C. 1395r(i)(5)(B) names no rule for an amount midway between two
    multiples; it rounds up here.
    """
    return float(
        (Decimal(repr(amount)) / 1_000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        * 1_000
    )


def medicare_irmaa_unmarried_amounts(
    cpi_u: InputSeries, projection: InputSeries, year: int
) -> tuple[tuple[float, ...], float]:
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
    window = get_average_for_12_months_ending_august(cpi_u, year - 1, projection)

    def adjust(amount: int, base_year: int) -> float:
        base = get_average_for_12_months_ending_august(cpi_u, base_year, projection)
        return _round_medicare_irmaa_amount(amount * (1 + max(window / base - 1, 0)))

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


def medicare_irmaa_thresholds(
    lower: tuple[float, ...], top: float
) -> dict[str, tuple[float, ...]]:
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
        # (C)(ii): twice the unmarried amounts for the calendar year, but 150
        # percent of the unmarried top amount for the calendar year (the
        # $500,000 amount as adjusted under (5)(C)). Under (5)(B), the
        # Secretary rounds only amounts increased under (A) or (C).
        "joint": (0, *(2 * amount + 1 for amount in lower), 1.5 * top),
        # (C)(iii): each amount less the unmarried threshold amount, with no
        # adjustment at or below that threshold ((i)(1)).
        "separate": (0, lower[0] + 1, top - lower[0]),
    }


def irmaa_threshold(inputs: CalculationInputs) -> dict[str, float]:
    """A threshold of a Medicare Part B or Part D IRMAA scale.

    Part D uses the Part B thresholds (42 U.S.C. 1395w-113(a)(7)(A) and
    (B)(i)(I)). Each year after the last CMS-published one is calculated from
    the statutory amounts (``medicare_irmaa_unmarried_amounts``), not chained
    from the year before's rounded values.
    """
    status, bracket = _irmaa_scale_and_bracket(inputs.path)
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    projection = InputSeries.of_input(inputs, TAX_YEAR_CPI_U)
    values = {}
    for year in _years_after_law(inputs, projection.last_year):
        thresholds = medicare_irmaa_thresholds(
            *medicare_irmaa_unmarried_amounts(cpi_u, projection, year)
        )[status]
        values[january(year)] = float(thresholds[bracket])
    return values


PART_D_BASE_BENEFICIARY_PREMIUM = (
    "calibration.gov.hhs.cms.medicare_part_d_base_beneficiary_premium_per_enrollee"
)
PART_D_BASE_BENEFICIARY_PREMIUM_PERCENT = (
    "gov.hhs.medicare.part_d.base_beneficiary_premium_percent"
)


def part_d_irmaa_amount(inputs: CalculationInputs) -> dict[str, float]:
    """A Medicare Part D income-related monthly adjustment amount.

    42 U.S.C. 1395w-113(a)(7)(B): the Medicare Trustees' projected base
    beneficiary premium times the applicable percentage less the base
    beneficiary premium percent, divided by that percent. CMS publishes the
    amounts to the nearest 10 cents. The base beneficiary premium percent
    falls from 25.5 percent to the (a)(9) percent in 2030, which raises every
    amount.
    """
    status, bracket = _irmaa_scale_and_bracket(inputs.path)
    if bracket == 0:
        raise ValueError(f"{inputs.path}: the first IRMAA bracket has no amount.")
    applicable = MEDICARE_IRMAA_APPLICABLE_PERCENTAGES[status][bracket - 1]
    premium = InputSeries.of_input(inputs, PART_D_BASE_BENEFICIARY_PREMIUM)
    percent = InputSeries.of_input(inputs, PART_D_BASE_BENEFICIARY_PREMIUM_PERCENT)
    return {
        january(year): medicare_part_d_irmaa_amount(
            premium(january(year)), applicable, percent(january(year))
        )
        for year in _years_after_law(inputs, premium.last_year)
    }


def medicare_part_d_irmaa_amount(
    base_beneficiary_premium: float,
    applicable_percentage: float,
    base_percent: float,
) -> float:
    """42 U.S.C. 1395w-113(a)(7)(B)'s monthly adjustment amount: the base
    beneficiary premium times the applicable percentage less the base
    percent, over the base percent, to the nearest 10 cents with halves up.
    Each input is read as the decimal it prints as."""
    applicable = Decimal(repr(applicable_percentage))
    base = Decimal(repr(base_percent))
    amount = Decimal(repr(base_beneficiary_premium)) * (applicable - base) / base
    return float(amount.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


SPOUSAL_INDEXING = (
    "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.indexing"
)
SPOUSAL_BASE_YEAR = f"{SPOUSAL_INDEXING}.base_year"
SPOUSAL_REFERENCE_MONTH = f"{SPOUSAL_INDEXING}.reference_month"
SPOUSAL_ROUNDING_INTERVAL = f"{SPOUSAL_INDEXING}.percentage_rounding_interval"


def spousal_impoverishment_multiplier(
    series: Mapping[str, InputSeries], year: int
) -> float:
    """CMS's cumulative 42 U.S.C. 1396r-5(g) CPI-U adjustment multiplier.

    The statutory CSRA and MMMNA bases are adjusted by CPI-U growth from
    September 1988 to September before the eligibility year. CMS's annual
    bulletins state this cumulative percentage to one decimal place: the 2026
    increase is 171.1%, giving a multiplier of 2.711. The percentage is
    rounded only when ``indexing.percentage_rounding_interval`` is positive
    (it is 0). This cumulative calculation avoids compounding rounded annual
    increases.

    Published not seasonally adjusted Septembers take precedence. Beyond the
    last publication, the model's projected CPI-U growth is applied to that
    published level. Normalizing the forecast at the last common month
    avoids treating the level difference between the seasonally adjusted
    forecast and the published series as inflation.
    """
    september = series[CPI_U_NSA_SEPTEMBER]
    cpi_u = series[CPI_U]
    date = january(year)
    base_year = int(series[SPOUSAL_BASE_YEAR](date))
    reference_month = int(series[SPOUSAL_REFERENCE_MONTH](date))
    rounding_interval = Decimal(str(series[SPOUSAL_ROUNDING_INTERVAL](date)))
    base_date = f"{base_year}-{reference_month:02d}-01"
    current_date = f"{year - 1}-{reference_month:02d}-01"
    published_dates = {entry.instant_str for entry in september.values_list}
    base = Decimal(str(september(base_date)))
    if current_date in published_dates:
        current = Decimal(str(september(current_date)))
    else:
        anchor_date = max(date for date in published_dates if date < current_date)
        anchor = Decimal(str(september(anchor_date)))
        projected_current = Decimal(
            str(get_projected_cpi_u_for_month(cpi_u, instant(current_date)))
        )
        projected_anchor = Decimal(
            str(get_projected_cpi_u_for_month(cpi_u, instant(anchor_date)))
        )
        current = anchor * projected_current / projected_anchor
    if rounding_interval > 0:
        change = 100 * (current / base - 1)
        rounded_change = (change / rounding_interval).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        ) * rounding_interval
        return float(1 + max(rounded_change, 0) / 100)
    return float(max(current / base, Decimal(1)))


def spousal_impoverishment_standard(inputs: CalculationInputs) -> dict[str, float]:
    """A federal CSRA bound or the MMMNA maximum under 42 U.S.C. 1396r-5(g).

    Each year after the last published standard applies the cumulative CPI-U
    multiplier (``spousal_impoverishment_multiplier``) to the statutory
    dollar base that ``arguments.base`` names, effective January 1, to the
    cent. July's minimum MMMNA follows the separate poverty-guideline
    schedule and is not calculated here.
    """
    series = {
        path: InputSeries.of_input(inputs, path)
        for path in (
            CPI_U_NSA_SEPTEMBER,
            CPI_U,
            SPOUSAL_BASE_YEAR,
            SPOUSAL_REFERENCE_MONTH,
            SPOUSAL_ROUNDING_INTERVAL,
        )
    }
    statutory_base = InputSeries.of_input(inputs, inputs.arguments["base"])
    values = {}
    for year in _years_after_law(inputs, series[CPI_U].last_year):
        date = january(year)
        rounding_interval = Decimal(str(series[SPOUSAL_ROUNDING_INTERVAL](date)))
        value = Decimal(str(statutory_base(date))) * Decimal(
            str(spousal_impoverishment_multiplier(series, year))
        )
        if rounding_interval == 0:
            value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        values[date] = float(value)
    return values


AGRICULTURAL_HOME_EQUITY_LIMIT = (
    "gov.hhs.medicaid.eligibility.long_term_care.home_equity.agricultural_limit"
)
# P.L. 119-21 section 71108(c): the $1,000,000 cap on non-agricultural homes
# applies beginning January 1, 2028.
HOME_EQUITY_NON_AGRICULTURAL_CAP_START_YEAR = 2028


def home_equity_non_agricultural_limit(
    inputs: CalculationInputs,
) -> dict[str, float]:
    """The Medicaid long-term care home equity limit for a home that isn't
    agricultural.

    Before P.L. 119-21 section 71108 caps it at $1,000,000 from 2028, each
    year the file states no value for takes the agricultural limit, which
    42 U.S.C. 1396p(f)(1)(C) indexes.
    """
    agricultural = InputSeries.of_input(inputs, AGRICULTURAL_HOME_EQUITY_LIMIT)
    stated = InputSeries.own(inputs).years()
    return {
        january(year): agricultural(january(year))
        for year in range(min(stated) + 1, HOME_EQUITY_NON_AGRICULTURAL_CAP_START_YEAR)
        if year not in stated
    }


# Medicaid post-PHE continuous-enrollment unwinding disproportionately shed
# lower-cost children and adults in 2024 and 2025, lifting CMS NHE Table 17
# aggregate Medicaid spending per enrollee by +16.6% (2024) and +12.6% (2025).
# Transitions into these years bridge per-enrollee medical-cost growth with
# CMS NHE Table 1 overall per capita National Health Expenditures (+6.1% in
# 2024, +6.5% in 2025) so unwinding composition shifts are not double-counted
# on top of matched state baselines.
MEDICAID_UNWINDING_BRIDGE_YEARS = frozenset({2024, 2025})
MEDICAID_SPENDING_PER_ENROLLEE = (
    "calibration.gov.hhs.cms.medicaid_spending_per_enrollee"
)
NHE_PER_CAPITA = "calibration.gov.hhs.cms.nhe_per_capita"
POPULATION = "calibration.gov.census.populations.total"


def _positive(series: InputSeries, year: int, value: object) -> float:
    if (
        value is None
        or isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(
            f"{series.name} on {january(year)} must be positive and finite; "
            f"got {value!r}."
        )
    return float(value)


def _january_values(series: InputSeries) -> dict[int, float]:
    return {
        int(entry.instant_str[:4]): entry.value
        for entry in series.values_list
        if entry.instant_str.endswith("-01-01")
    }


def medicaid_per_enrollee_index(
    inputs: CalculationInputs,
    first_year: int,
    last_year: int,
    nhe_through: int,
) -> dict[int, float]:
    """A chained index of Medicaid medical-cost growth per enrollee, 1 in
    ``first_year``.

    The growth into a year up to ``nhe_through`` and into each unwinding
    bridge year (``MEDICAID_UNWINDING_BRIDGE_YEARS``) is CMS NHE Table 1 per
    capita National Health Expenditures growth; into any other year it is
    CMS NHE Table 17 Medicaid spending per enrollee growth (2026-2034
    projections, then the Medicare Trustees' long-range health spending
    glide).
    """
    medicaid = InputSeries.of_input(inputs, MEDICAID_SPENDING_PER_ENROLLEE)
    nhe = InputSeries.of_input(inputs, NHE_PER_CAPITA)
    medicaid_values = _january_values(medicaid)
    nhe_values = _january_values(nhe)
    index = {first_year: 1.0}
    for year in range(first_year + 1, last_year + 1):
        if year <= nhe_through or year in MEDICAID_UNWINDING_BRIDGE_YEARS:
            series, values = nhe, nhe_values
        else:
            series, values = medicaid, medicaid_values
        before = _positive(series, year - 1, values.get(year - 1))
        current = _positive(series, year, values.get(year))
        following = index[year - 1] * (current / before)
        if not math.isfinite(following) or following <= 0:
            raise ValueError(
                f"Computed Medicaid per-enrollee index overflowed in {year}: "
                f"{following!r}."
            )
        index[year] = following
    return index


def _grown_after_each_value(
    own: InputSeries,
    years: range,
    growth: Callable[[int, int], float],
) -> dict[str, float]:
    """For each year in ``years`` without a January value, the latest value
    before it times ``growth(year, year of that value)``.

    A value dated in the middle of a year becomes the one later years grow
    from. Every value must be a non-negative, finite number.
    """
    entries = sorted((entry.instant_str, entry.value) for entry in own.values_list)
    for date, value in entries:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise ValueError(
                f"{own.name} on {date} must be non-negative and finite; got {value!r}."
            )
    first_year = int(entries[0][0][:4])
    by_year: dict[int, list[tuple[str, float]]] = {}
    for date, value in entries:
        by_year.setdefault(int(date[:4]), []).append((date, value))
    anchor_year = first_year
    anchor_value = by_year[first_year][-1][1]
    values = {}
    for year in range(first_year + 1, years.stop):
        year_entries = by_year.get(year, [])
        date = january(year)
        if any(entry_date == date for entry_date, _ in year_entries):
            anchor_year = year
            anchor_value = next(
                value for entry_date, value in year_entries if entry_date == date
            )
        elif year in years:
            projected = anchor_value * growth(year, anchor_year)
            if not math.isfinite(projected) or projected < 0:
                raise ValueError(
                    f"Projected {own.name} on {date} must be finite and "
                    f"non-negative; got {projected!r}."
                )
            values[date] = projected
        mid_year_entries = [
            (entry_date, value)
            for entry_date, value in year_entries
            if entry_date != date
        ]
        if mid_year_entries:
            anchor_year = year
            anchor_value = mid_year_entries[-1][1]
    return values


def medicaid_total(inputs: CalculationInputs) -> dict[str, float]:
    """A state's Medicaid enrollment or spending total in a federal fiscal
    year after its last authored one.

    Enrollment grows with CBO's total population; spending with population
    times the unwinding-bridged medical-cost index
    (``medicaid_per_enrollee_index``), so implied spending per enrollee
    follows that index, as ``medicaid_per_enrollee`` does.
    ``arguments.with_spending_per_enrollee`` says which.
    """
    own = InputSeries.own(inputs)
    population = InputSeries.of_input(inputs, POPULATION)
    last_year = inputs.arguments["last_year"]
    januarys = set(_january_values(own))
    first_missing = min(
        year
        for year in range(own.years()[0] + 1, last_year + 2)
        if year not in januarys
    )
    if first_missing > last_year:
        return {}
    population_by_year = {
        year: _positive(population, year, population(january(year)))
        for year in range(first_missing - 1, last_year + 1)
    }
    if inputs.arguments["with_spending_per_enrollee"]:
        index = medicaid_per_enrollee_index(
            inputs, first_missing - 1, last_year, nhe_through=first_missing - 1
        )

        def growth(year: int, anchor_year: int) -> float:
            factor = population_by_year[year] / population_by_year[anchor_year]
            factor *= index[year] / index[anchor_year]
            return factor

    else:

        def growth(year: int, anchor_year: int) -> float:
            return population_by_year[year] / population_by_year[anchor_year]

    return _grown_after_each_value(own, range(first_missing, last_year + 1), growth)


def medicaid_per_enrollee(inputs: CalculationInputs) -> dict[str, float]:
    """A MACPAC or MedPAC per-enrollee Medicaid benchmark in each year from
    ``arguments.first_year`` without an authored value.

    Years after the FY 2024 entry grow from it, and years before the first
    entry from that entry, with the unwinding-bridged medical-cost index
    (``medicaid_per_enrollee_index``), which takes CMS NHE per capita growth
    through 2023: CMS NHE Table 17 Medicaid spending per enrollee is distorted
    by continuous enrollment in 2020-2022.
    """
    own = InputSeries.own(inputs)
    first_year = inputs.arguments["first_year"]
    last_year = inputs.arguments["last_year"]
    entries = sorted((entry.instant_str, entry.value) for entry in own.values_list)
    first_date, first_value = entries[0]
    first_authored_year = int(first_date[:4])
    index = medicaid_per_enrollee_index(
        inputs,
        min(first_year, first_authored_year),
        max(last_year, first_authored_year),
        nhe_through=2023,
    )
    values = {}
    for year in range(first_year, min(first_authored_year, last_year + 1)):
        values[january(year)] = first_value * (index[year] / index[first_authored_year])
    if first_year <= first_authored_year <= last_year and not first_date.endswith(
        "-01-01"
    ):
        values[january(first_authored_year)] = first_value
    values.update(
        _grown_after_each_value(
            own,
            range(first_year, last_year + 1),
            lambda year, anchor_year: index[year] / index[anchor_year],
        )
    )
    return values


ACA_PHI_PER_ENROLLEE = "calibration.gov.hhs.cms.phi_excluding_medigap_per_enrollee"
ACA_GDP_PER_CAPITA = "calibration.gov.hhs.cms.gdp_per_capita"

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


def _exact_long_range_growth_rate(
    year: int,
    last_projected_year: int,
    short_range_growth: Fraction,
    long_range_growth: Mapping[int, Fraction],
) -> Fraction:
    """The growth rate on a straight path from the short-range rate to each
    long-range knot in turn, in exact rational arithmetic, so the glide stays
    exact through statutory half-up rounding."""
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
    0.01 percentage point (0.0001), half up, per Rev. Proc. 2014-37 section 4.

    Exact ``Fraction`` arithmetic avoids intermediate decimal or float
    truncation on repeating denominators that could move an exact 0.00005 tie
    down.
    """
    scaled = rate * 10_000
    rounded_bps = (2 * scaled.numerator + scaled.denominator) // (
        2 * scaled.denominator
    )
    return rounded_bps / 10_000


def _positive_fraction(
    series: InputSeries, values: Mapping[int, float], year: int
) -> Fraction:
    raw = values.get(year)
    if (
        raw is None
        or isinstance(raw, bool)
        or not isinstance(raw, (int, float))
        or not math.isfinite(raw)
        or raw <= 0
    ):
        raise ValueError(
            f"{series.name} on {january(year)} must be a positive, finite, "
            f"explicit January value; got {raw!r}."
        )
    return Fraction(Decimal(repr(raw)))


def aca_required_contribution_percentage(
    inputs: CalculationInputs,
) -> dict[str, list[float]]:
    """An ACA applicable percentage table after the last IRS-published year.

    Under 26 U.S.C. 36B(b)(3)(A)(ii), Rev. Proc. 2014-37 sections 3-4, 90 FR
    27074 and Rev. Proc. 2026-26 section 2, each tax year's applicable
    percentages are indexed by the quotient of private health insurance
    spending per enrollee (excluding Medigap) growth over per capita GDP
    growth for the preceding calendar year, rounded to the nearest 0.01
    percentage point (0.0001), half up.

    Each table is a list of rates, which no uprating rounding applies to, so
    this function calculates them. Each bracket rate is spliced cumulatively
    from the last published table with exact rational CMS NHE Table 17 (PHI
    excluding Medigap) and Table 1 (GDP per capita) ratios, through the year
    after CMS's last projection. Rev. Proc. 2014-37 section 4 multiplies the
    preceding year's calculated table and rounds each annual result, allowing
    annual data revisions; on one fixed CMS projection, splicing from the
    published table avoids multi-year rounding drift (chaining rounded annual
    projections would give a 10.48% top rate in 2029 against 10.47%). After
    that, the annual excess of health over GDP growth glides linearly from
    CMS's last projected rate to the 2026 Medicare Trustees' long-range
    excess growth, applied to the unrounded cumulative ratio, up to
    ``arguments.last_year``.

    Treasury and IRS found the failsafe exception of 36B(b)(3)(A)(ii)(II)-
    (III) applied for 2026 (Rev. Proc. 2025-25 section 1) and 2027 (Rev. Proc.
    2026-26 section 1); this projection assumes the additional CPI adjustment
    doesn't apply after 2027.
    """
    phi = InputSeries.of_input(inputs, ACA_PHI_PER_ENROLLEE)
    gdp = InputSeries.of_input(inputs, ACA_GDP_PER_CAPITA)
    own = InputSeries.own(inputs)
    last_year = inputs.arguments["last_year"]
    anchor = own.last_entry
    anchor_year = own.last_year
    if anchor_year >= last_year:
        return {}
    base_rates = []
    for rate in anchor.value:
        if (
            isinstance(rate, bool)
            or not isinstance(rate, (int, float))
            or not math.isfinite(rate)
            or rate < 0
        ):
            raise ValueError(
                f"{inputs.path} on {anchor.instant_str} contains an invalid "
                f"rate: {rate!r}."
            )
        base_rates.append(Fraction(Decimal(repr(rate))))
    phi_values = _january_values(phi)
    gdp_values = _january_values(gdp)
    last_cms_year = min(phi.last_year, gdp.last_year)
    first_reference_year = anchor_year - 1
    last_reference_year = last_year - 1
    needs_glide = last_reference_year > last_cms_year
    cms_start = (
        min(first_reference_year, last_cms_year - 1)
        if needs_glide
        else first_reference_year
    )
    cms_end = last_cms_year if needs_glide else last_reference_year
    excess = {
        year: _positive_fraction(phi, phi_values, year)
        / _positive_fraction(gdp, gdp_values, year)
        for year in range(cms_start, cms_end + 1)
    }
    if needs_glide:
        short_range_growth = excess[last_cms_year] / excess[last_cms_year - 1] - 1
        for year in range(last_cms_year + 1, last_reference_year + 1):
            growth = _exact_long_range_growth_rate(
                year,
                last_cms_year,
                short_range_growth,
                ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH,
            )
            excess[year] = excess[year - 1] * (1 + growth)
    base = excess[anchor_year - 1]
    return {
        january(year): [
            _round_aca_applicable_percentage(rate * excess[year - 1] / base)
            for rate in base_rates
        ]
        for year in range(anchor_year + 1, last_year + 1)
    }
