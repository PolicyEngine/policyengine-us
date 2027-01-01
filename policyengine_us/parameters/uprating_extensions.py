"""Amounts and series that the model projects through 2100 from the law's indexes.

``project_amounts_from_indexes_and_forecasts`` runs as a step of building the
law's parameters, after core's ``grow`` step has calculated the price indexes
and forecasts these read (``policyengine_us.parameter_calculations``). Each
function writes its values with ``Parameter.update``.
"""

import bisect
import datetime
import math
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Dict, Mapping, Optional, Tuple

from policyengine_us.model_api import *
from policyengine_core.parameters import read_uprating
from policyengine_core.periods import instant
from policyengine_us.parameter_calculations.long_range import (
    ACA_EXCESS_HEALTH_COST_LONG_RANGE_GROWTH,
)
from policyengine_us.parameter_calculations.price_indexes import (
    get_average_for_12_months_ending_august,
    get_cpi_u_average_for_12_months_ending_august,
    get_projected_cpi_u_for_month,
)


# Medicaid post-PHE continuous-enrollment unwinding disproportionately shed
# lower-cost children and adults in 2024 and 2025, lifting CMS NHE Table 17
# aggregate Medicaid spending per enrollee by +16.6% (2024) and +12.6% (2025).
# Transitions into these years bridge per-enrollee medical-cost growth with
# CMS NHE Table 1 overall per capita National Health Expenditures (+6.1% in
# 2024, +6.5% in 2025) so unwinding composition shifts are not double-counted
# on top of matched state baselines.
MEDICAID_UNWINDING_BRIDGE_YEARS = frozenset({2024, 2025})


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
    rounding would send exact ties to even, so the bounds are written here.
    Bracket-adjustment amounts are not bounds and stay fixed. The build
    calls this once, after core's ``grow`` step, so the values written here
    from AR_FIRST_INDEXED_YEAR on replace those that core's growth gave each
    bound. It reads each bound's 2026 value, a law value, as the statutory
    base.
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
        if meta is None:
            continue
        # Whichever form the file writes, as core's four-part structure.
        rule = read_uprating(meta, parameter=parameter).rule
        if getattr(rule, "index", None) is None:
            continue
        if rule.index.parameter != AR_INCOME_TAX_INDEX:
            continue
        interval = rule.rounding.interval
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
    """Project ACA applicable percentage tables after the last IRS-published year.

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

    targets = (rcp.initial, rcp.final)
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

    # Validate both active rate arrays before computing or writing either target.
    validated_bases = []
    for parameter, last_year, anchor_year in active_targets:
        raw_base_rates = parameter(f"{anchor_year}-01-01")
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
            parameter.update(period=f"year:{year}-01-01:1", value=projected)
        parameter.update(
            start=instant(f"{end_year}-01-01"),
            value=parameter(f"{end_year}-01-01"),
        )


def _listed_states(node: ParameterNode) -> Dict[str, Parameter]:
    """The parameters of ``node``, a table by state, for the states its file lists.

    Core's ``match_variable_structure`` step, which runs before these
    functions, gives each state code the file doesn't list a value of 0 from
    0000-01-01. Those have nothing to project.
    """
    return {
        name: child
        for name, child in node.children.items()
        if isinstance(child, Parameter)
        and min(entry.instant_str for entry in child.values_list) != "0000-01-01"
    }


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

    spending_states = _listed_states(spending_node)
    enrollment_states = _listed_states(enrollment_node)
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
        group_name: _listed_states(getattr(per_enrollee, group_name))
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


def project_amounts_from_indexes_and_forecasts(parameters: ParameterNode) -> None:
    """Project the amounts and series that statutes and forecasts derive
    from the law's price indexes and forecasts, through 2100.

    Core's ``grow`` step has already calculated those indexes and forecasts,
    and has grown every parameter with ``uprating`` metadata; the functions
    here write their values over what it grew. Each must run after the
    functions whose values it reads.
    """
    END_YEAR = 2100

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

    extend_mi_homestead_credit(parameters, end_year=END_YEAR)

    # Arkansas uses capped positive CPI-U changes over September-August
    # windows, independently of the shared IRS chained CPI index.
    extend_ar_income_tax_uprating(parameters, end_year=END_YEAR)

    # Washington's millionaires tax deduction uses an odd-year October
    # adjustment schedule, read from CPI-W through the projection horizon.
    extend_wa_millionaires_standard_deduction(parameters, end_year=END_YEAR)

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

    # Medicare Part A full and reduced premiums follow the Trustees' projected
    # standard premium, with the reduced premium 45 percent below the full one
    # (42 U.S.C. 1395i-2(d)).
    extend_medicare_part_a_premiums(parameters, end_year=END_YEAR)

    # The Medicare Part A deductible follows the Trustees' projected
    # deductible, rounded to $4 with midpoints rounded up (42 U.S.C.
    # 1395e(b)(1)).
    extend_medicare_part_a_deductible(parameters, end_year=END_YEAR)

    # Medicare IRMAA income thresholds follow 42 U.S.C. 1395r(i)(5)'s CPI-U
    # schedule (12 months ending August), computed from the statutory
    # amounts.
    extend_medicare_irmaa_thresholds(parameters, end_year=END_YEAR)

    # Medicare Part D income-related adjustment amounts follow 42 U.S.C.
    # 1395w-113(a)(7)(B) applied to the base beneficiary premium.
    extend_medicare_part_d_irmaa_amounts(parameters, end_year=END_YEAR)

    # Independent state schedules use unchained NSA observations and keep
    # published anchors; future monthly NSA values are explicitly forecasts.
    extend_vt_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_wi_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_nm_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)
    extend_ri_property_tax_relief(parameters, end_year=END_YEAR)

    # Louisiana's standard deduction and age-65 retirement income exemption
    # follow R.S. 47:294(B) and 47:44.1(A): the prior year's amount times the
    # prior calendar year's CPI-U increase, read from projected Decembers.
    extend_la_cpi_u_indexed_amounts(parameters, end_year=END_YEAR)

    # Medicaid long-term care home equity limits, CMS's rounded CPI-U method
    extend_medicaid_home_equity_limits(parameters, end_year=END_YEAR)

    # Part D low-income subsidy resource limits, raised by the unrounded
    # September-to-September CPI-U change under 42 U.S.C.
    # 1395w-114(a)(3)(E)(i), read from projected Septembers.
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
