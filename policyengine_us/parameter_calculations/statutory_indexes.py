"""The price indexes that statutes index their dollar amounts by.

Statutes that index a stated dollar amount from a base year give each tax
year that amount plus its increase, the amount times the cost-of-living
adjustment, rounded. Core grows such an amount from a base
(``grow_from.base`` in an ``uprating`` block):

    value(Y) = base + round(base * (index(Y) / index(base.period) - 1))

with ``limits.minimum: base`` holding it at the base, for statutes that add
"the percentage (if any) by which" the index exceeds its base-year level.
Each index here holds, at tax year Y, the statute's index for the calendar
year before Y, so a statute's base year B is ``base.period: B + 1``.

Each function is the ``calculated`` function of one index file. It reads the
price index series that the file declares as inputs, and gives the index for
every tax year from the file's first date, whose value the file leaves empty
(``null``), through the ``end_year`` argument. The value for ``end_year``
holds after it.
"""

from policyengine_core.parameters.calculated import CalculationInputs
from policyengine_core.periods import instant

from policyengine_us.parameter_calculations.declared_inputs import DeclaredInputs
from policyengine_us.parameter_calculations.price_indexes import (
    HSA_CONTRIBUTION_LIMIT_BASE_YEAR,
    get_average_for_12_months_ending_march,
    get_cpi_u_average_for_12_months_ending_august,
    get_hsa_cola_denominator,
    get_irs_cola_denominator,
    get_irs_cpi,
    get_or_ctc_cpi_base,
    get_projected_cpi_u_for_month,
    law_values,
)


def _tax_years(inputs: CalculationInputs) -> range:
    """The tax years an index covers: from its file's first date to ``end_year``."""
    first_year = int(min(entry.date for entry in inputs.own_values)[:4])
    return range(first_year, inputs.arguments["end_year"] + 1)


def _by_date(values: dict[int, float]) -> dict[str, float]:
    return {f"{year}-01-01": value for year, value in values.items()}


def irs_uprating(inputs: CalculationInputs) -> dict[str, float]:
    """``gov.irs.uprating``: the C-CPI-U under 26 U.S.C. 1(f)(6)(B).

    For tax year Y, the C-CPI-U for calendar year Y - 1, averaged over the
    12 months ending August 31 (``get_irs_cpi``). The tax brackets and the
    other amounts that 1(f)(3) indexes grow with it.
    """
    parameters = DeclaredInputs(inputs)
    return _by_date(
        {year: get_irs_cpi(parameters, year - 1) for year in _tax_years(inputs)}
    )


def chained_cpi_index(inputs: CalculationInputs) -> dict[str, float]:
    """``gov.irs.indexing.c_cpi_u``, the 26 U.S.C. 1(f)(3) index.

    For tax year Y, the index for calendar year Y - 1: from 2016, the C-CPI-U
    averaged over the 12 months ending August 31 (1(f)(6)(B)); before 2016,
    ``get_irs_cola_denominator``'s value for that year, the CPI-U over the
    same months times the 1(f)(3)(B) ratio for 2016. So for a provision that
    substitutes base year B (2016 or earlier) for 2016 in 1(f)(3)(A)(ii),
    index(Y) / index(B + 1) - 1 is ``get_irs_cola(parameters, Y, B)`` before
    its floor at zero, which ``limits.minimum: base`` applies. Before 2018
    the IRS indexed by the CPI-U, and the ratio of two pre-2017 values is the
    CPI-U ratio it used.
    """
    parameters = DeclaredInputs(inputs)
    values = {}
    for year in _tax_years(inputs):
        calendar_year = year - 1
        if calendar_year >= 2016:
            values[year] = get_irs_cpi(parameters, calendar_year)
        else:
            values[year] = get_irs_cola_denominator(parameters, calendar_year)
    return _by_date(values)


def hsa_index(inputs: CalculationInputs) -> dict[str, float]:
    """``gov.irs.indexing.hsa_c_cpi_u``, the 26 U.S.C. 223(g)(1) index.

    For tax year Y, the index for calendar year Y - 1, averaged over the 12
    months ending March 31, as 223(g)(1) applies 1(f)(4): for the 1997 base
    year, ``get_hsa_cola_denominator``; from calendar year 2017, the C-CPI-U;
    for calendar years 1998 to 2016, when 223(g) indexed by the CPI-U, the
    CPI-U scaled to the denominator. So index(Y) / index(1998) - 1 is
    ``get_hsa_cola(parameters, Y)`` before its floor at zero from 2018, and
    the CPI-U adjustment before.
    """
    parameters = DeclaredInputs(inputs)
    cpi = parameters.gov.bls.cpi
    denominator = get_hsa_cola_denominator(parameters)
    cpi_u_base_year = get_average_for_12_months_ending_march(
        cpi.cpi_u, HSA_CONTRIBUTION_LIMIT_BASE_YEAR
    )
    values = {}
    for year in _tax_years(inputs):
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
    return _by_date(values)


def medical_care_index(inputs: CalculationInputs) -> dict[str, float]:
    """``gov.irs.indexing.medical_care_c_cpi_u``, for the long-term care
    premium limits.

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
    cpi = DeclaredInputs(inputs).gov.bls.cpi
    unchained = cpi.cpi_u_medical_care_nsa_august
    chained = cpi.c_cpi_u_medical_care_august
    ratio_2016 = chained("2016-08-01") / unchained("2016-08-01")
    # A value a reform sets is not a published August.
    last_august = max(int(value.instant_str[:4]) for value in law_values(chained))
    last_chained = chained(f"{last_august}-08-01")
    projection = cpi.cpi_u_medical_care
    values = {}
    for year in _tax_years(inputs):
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
    return _by_date(values)


def or_ctc_index(inputs: CalculationInputs) -> dict[str, float]:
    """The Oregon Kids' Credit index, ORS 315.273(5).

    For the 2023 base year, ``get_or_ctc_cpi_base``, the second-quarter 2022
    CPI-U; for each later tax year Y, the CPI-U averaged over the 12 months
    ending August 31 of Y - 1. So index(Y) / index(2023) - 1 is
    ``get_or_ctc_cola(parameters, Y)`` before its floor at zero.
    """
    parameters = DeclaredInputs(inputs)
    first_year, *later_years = _tax_years(inputs)
    values = {first_year: get_or_ctc_cpi_base(parameters)}
    for year in later_years:
        values[year] = get_cpi_u_average_for_12_months_ending_august(
            parameters, year - 1
        )
    return _by_date(values)


def _cpi_u_for_the_year_before(inputs: CalculationInputs) -> dict[str, float]:
    """For each tax year Y, the CPI-U averaged over the 12 months ending
    August 31 of Y - 1."""
    parameters = DeclaredInputs(inputs)
    return _by_date(
        {
            year: get_cpi_u_average_for_12_months_ending_august(parameters, year - 1)
            for year in _tax_years(inputs)
        }
    )


def nyc_credit_index(inputs: CalculationInputs) -> dict[str, float]:
    """The NYC income tax elimination credit index, Tax Law § 1310(h).

    For tax year Y, the CPI-U averaged over the 12 months ending August 31 of
    Y - 1 (§ 1310(h)(3)(A)); the 2025 value, the base for the statutory
    amounts, is the 2024 index. So index(Y) / index(2025) - 1 is
    ``get_nyc_income_tax_elimination_credit_cola(parameters, Y)`` before its
    floor at zero.
    """
    return _cpi_u_for_the_year_before(inputs)


def ut_credit_index(inputs: CalculationInputs) -> dict[str, float]:
    """The Utah taxpayer credit index, Utah Code 59-10-1018(5) and (6).

    For tax year Y, the CPI for calendar year Y - 1, which (5)(d) and (6)(c)
    take from 26 U.S.C. 1(f)(4) and (5): the unchained CPI-U averaged over the
    12 months ending August 31 of Y - 1, not the C-CPI-U of 1(f)(6). The 2021
    value, the base for the statutory amounts, is the calendar year 2020
    index. So index(Y) / index(2021) is one plus the percentage change that
    (5)(a) and (6)(a) apply to the $15,095, $22,643 and $1,750 amounts.
    """
    return _cpi_u_for_the_year_before(inputs)


def ny_itemized_phase_out_index(inputs: CalculationInputs) -> dict[str, float]:
    """The pre-TCJA 26 U.S.C. § 68(b)(2) index retained by NY Tax Law § 615(a).

    Tax year Y uses the CPI-U for the 12 months ending August 31 of Y - 1.
    The 2013 index holds the corresponding calendar year 2012 base.
    """
    return _cpi_u_for_the_year_before(inputs)


def mt_tuition_index(inputs: CalculationInputs) -> dict[str, float]:
    """The Montana tuition subtraction index, MCA 15-30-2120(11).

    For tax year Y, the CPI-U (MCA 15-30-2101(1)) for June of Y - 1; the 2025
    value, the base for the statutory amounts, is the June 2024 index. So
    index(Y) / index(2025) is the inflation factor that (11) applies to the
    15-30-2120(5)(a) caps. An unobserved June is interpolated toward CBO's
    projections (``get_projected_cpi_u_for_month``).
    """
    cpi_u = DeclaredInputs(inputs).gov.bls.cpi.cpi_u
    return _by_date(
        {
            year: get_projected_cpi_u_for_month(cpi_u, instant(f"{year - 1}-06-01"))
            for year in _tax_years(inputs)
        }
    )
