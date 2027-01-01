"""Price index averages and months that statutes and projections read.

Each function reads a monthly price index series as a ``Parameter`` offers
it: called with a date, and through ``values_list``. Those that take
``parameters`` read the series under ``parameters.gov.bls.cpi``. The
calculated indexes in ``statutory_indexes`` pass the inputs their files
declare (``declared_inputs.DeclaredInputs``); the amounts that
``parameters/uprating_extensions.py`` projects pass the built parameter tree.
"""

from typing import Optional

from policyengine_core.commons.formulas import MONTHS_IN_YEAR
from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import MONTH, Instant, instant


def law_values(series) -> list:
    """A series' dated values with no value that a reform sets, newest first.

    A calculated parameter reads its inputs as ``InputSeries``, which hold the
    law's values apart (``law_values_list``); the functions that
    ``parameters/uprating_extensions.py`` runs read the built tree, whose
    parameters hold the law's values.
    """
    return getattr(series, "law_values_list", series.values_list)


def _last_observation(cpi) -> Instant:
    """The last BLS observation in a monthly price index series.

    February instants can hold CBO's annual projections, so only other
    instants identify the end of the observed monthly series (one month
    conservative when observations end exactly on a February). A value that
    a reform sets, on any day, is not an observation, so only the law's
    values count.
    """
    return max(
        instant(value.instant_str)
        for value in law_values(cpi)
        if not value.instant_str.endswith("-02-01")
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
    last_observation = _last_observation(cpi)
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
    last_observation = _last_observation(cpi)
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
