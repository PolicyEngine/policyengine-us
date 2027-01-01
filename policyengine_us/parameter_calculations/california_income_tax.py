"""California's indexed income tax amounts.

California indexes its brackets, exemption credits and the exemption phase-out
by the change in the California CPI from June to June, rounded to a tenth of a
percent (Cal. Rev. & Tax. Code § 17041(h)), and rounds each amount to a whole
dollar; joint and surviving spouse brackets round half the threshold to a
dollar before doubling, as in Schedules X and Y. The Franchise Tax Board
publishes the rate for each year (``gov.states.ca.tax.income.indexing``); for
other years it follows from ``gov.states.ca.cpi``.
"""

from decimal import ROUND_HALF_UP, Decimal

from policyengine_core.parameters.calculated import CalculationInputs

from policyengine_us.parameter_calculations.declared_inputs import InputSeries

INDEXING = "gov.states.ca.tax.income.indexing"
CPI = "gov.states.ca.cpi"


def _annual_factors(inputs: CalculationInputs) -> list[tuple[str, Decimal]]:
    """One plus the indexing rate for each date, oldest first.

    A published rate wins. On any other date that ``CPI`` has a value, the
    rate is the CPI's growth from its previous value, rounded half up to
    ``rate_rounding`` (in the indexing parameter's metadata).
    """
    indexing = InputSeries(inputs, INDEXING)
    factors = {
        entry.instant_str: 1 + Decimal(str(entry.value))
        for entry in indexing.values_list
        if entry.value is not None
    }
    rate_precision = Decimal(str(inputs.parameters[INDEXING].metadata["rate_rounding"]))
    cpi = InputSeries(inputs, CPI).values_list[::-1]
    for prior, current in zip(cpi, cpi[1:]):
        date = current.instant_str
        if date not in factors:
            growth = Decimal(str(current.value)) / Decimal(str(prior.value)) - 1
            factors[date] = 1 + growth.quantize(rate_precision, rounding=ROUND_HALF_UP)
    return sorted(factors.items())


def grow_with_california_indexing(inputs: CalculationInputs) -> dict[str, int]:
    """Each year's amount after the latest law value: the previous year's
    amount times one plus that year's indexing rate, rounded half up to a
    multiple of the ``interval`` argument (1, or 2 for the brackets that
    round half the threshold before doubling)."""
    interval = inputs.arguments["interval"]
    latest = next(entry for entry in inputs.own_values if entry.value is not None)
    amount = Decimal(str(latest.value))
    values = {}
    for date, factor in _annual_factors(inputs):
        if date <= latest.date:
            continue
        units = (amount * factor / interval).to_integral_value(ROUND_HALF_UP)
        amount = units * interval
        values[date] = int(amount)
    return values
