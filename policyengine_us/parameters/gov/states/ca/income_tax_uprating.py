from decimal import ROUND_HALF_UP, Decimal

from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.parameters.parameter_at_instant import ParameterAtInstant


def uprate_ca_income_tax_parameters(parameters: ParameterNode) -> None:
    """Project California tax amounts from the last whole-dollar value."""
    ca = parameters.gov.states.ca
    income = ca.tax.income
    indexing = income.indexing
    published_rates = {
        value.instant_str: Decimal(str(value.value)) for value in indexing.values_list
    }
    rate_precision = Decimal(str(indexing.metadata["rate_rounding"]))
    cpi = ca.cpi.values_list[::-1]
    factors = {}
    for prior, current in zip(cpi, cpi[1:]):
        date = current.instant_str
        rate = published_rates.get(date)
        if rate is None:
            growth = Decimal(str(current.value)) / Decimal(str(prior.value)) - 1
            rate = growth.quantize(rate_precision, rounding=ROUND_HALF_UP)
        factors[date] = 1 + rate

    for parameter in income.get_descendants():
        if not isinstance(parameter, Parameter):
            continue
        interval = parameter.metadata.get("ca_indexing_interval")
        if interval is None:
            continue
        latest = parameter.values_list[0]
        amount = Decimal(str(latest.value))
        projections = []
        for date, factor in factors.items():
            if date <= latest.instant_str:
                continue
            # Joint and surviving spouse brackets round half the threshold
            # to a dollar before doubling, as in Schedules X and Y.
            units = (amount * factor / interval).to_integral_value(ROUND_HALF_UP)
            amount = units * interval
            projections.append(
                ParameterAtInstant(parameter.name, date, data=int(amount))
            )
        parameter.values_list[:0] = reversed(projections)
