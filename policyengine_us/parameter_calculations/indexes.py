"""Price indexes that statutory amounts grow with.

Each index is dated 1 January of the tax year whose amounts read it, so an
amount's uprating block reads it in the same year (``years_before: 0``).
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from policyengine_core.periods import instant

from policyengine_us.parameter_calculations._inputs import InputSeries, january
from policyengine_us.parameters.uprating_extensions import (
    get_average_for_12_months_ending_august,
    get_projected_cpi_u_for_month,
)

if TYPE_CHECKING:
    from policyengine_core.parameters.calculated import CalculationInputs

CPI_U = "gov.bls.cpi.cpi_u"
CPI_U_NSA = "gov.bls.cpi.cpi_u_nsa"
CPI_U_NSA_SEPTEMBER = "gov.bls.cpi.cpi_u_nsa_september"
TAX_YEAR_CPI_U = "gov.bls.cpi.tax_year_projection.cpi_u"


def vermont_cpi(inputs: CalculationInputs) -> dict[str, float]:
    """Vermont's CPI for each tax year, under 32 V.S.A. 5811(21)(C)-(D) and
    5822(b): the unchained, not seasonally adjusted CPI-U averaged over the 12
    months ending August 31 of the year before.

    A window with no observed month takes CBO's projected level of the
    national CPI-U average for that window, keyed by the tax year it indexes.
    Values run from ``arguments.first_year`` to the last year of that
    projection.
    """
    cpi = InputSeries.of_input(inputs, CPI_U_NSA)
    projection = InputSeries.of_input(inputs, TAX_YEAR_CPI_U)
    return {
        january(year): get_average_for_12_months_ending_august(
            cpi, year - 1, projection, splice_on_growth=False
        )
        for year in range(inputs.arguments["first_year"], projection.last_year + 1)
    }


def wisconsin_cpi(inputs: CalculationInputs) -> dict[str, float]:
    """Wisconsin's CPI for each tax year, under Wis. Stat. 71.05(22)(dt) and
    71.06(2e): the not seasonally adjusted CPI-U for August of the year before.

    An August after the last observation is a forecast, interpolated toward
    CBO's projections (``get_projected_cpi_u_for_month``). Values run from
    ``arguments.first_year`` to the year of the series' last value.
    """
    cpi = InputSeries.of_input(inputs, CPI_U_NSA)
    return {
        january(year): get_projected_cpi_u_for_month(cpi, instant(f"{year - 1}-08-01"))
        for year in range(inputs.arguments["first_year"], cpi.last_year + 1)
    }


def september_cpi_u_spliced(inputs: CalculationInputs) -> dict[str, float]:
    """The not seasonally adjusted CPI-U for September of the year before.

    CMS indexes the Medicaid home equity limits, SSA the Part D
    low-income subsidy and Medicare Savings Program resource limits, and New
    Mexico its low-income rebate and child credit, by September CPI-U. Each
    published September stands. A later September is
    the last published one grown by the change in the model's CPI-U between
    the two Septembers (``get_projected_cpi_u_for_month``), so the level
    difference between the seasonally adjusted forecast and the published
    series isn't counted as inflation. Values run from the year after the
    first published September to the year of CPI-U's last value.
    """
    september = InputSeries.of_input(inputs, CPI_U_NSA_SEPTEMBER)
    cpi_u = InputSeries.of_input(inputs, CPI_U)
    published = {
        int(entry.instant_str[:4]): entry.value
        for entry in september.values_list
        if entry.instant_str.endswith("-09-01")
    }
    last_published = max(published)
    last_published_level = Decimal(repr(published[last_published]))
    projected_last_published = Decimal(
        repr(get_projected_cpi_u_for_month(cpi_u, instant(f"{last_published}-09-01")))
    )
    values = {}
    for year in range(min(published) + 1, cpi_u.last_year + 1):
        reference_year = year - 1
        if reference_year in published:
            values[january(year)] = published[reference_year]
            continue
        projected = Decimal(
            repr(
                get_projected_cpi_u_for_month(cpi_u, instant(f"{reference_year}-09-01"))
            )
        )
        values[january(year)] = float(
            last_published_level * (projected / projected_last_published)
        )
    return values
