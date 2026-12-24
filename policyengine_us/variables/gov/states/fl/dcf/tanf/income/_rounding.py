import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, YEAR, has_input_for_period


CENTS_PER_DOLLAR = 100


def monthly_average(person, source, period):
    """Return a source's monthly average to the nearest cent (DCF 2420.0600)."""
    variable = person.simulation.tax_benefit_system.variables[source]
    if variable.definition_period == YEAR:
        annual = person(source, period.this_year).astype(np.float64)
    else:
        annual = person(source, period).astype(np.float64) * MONTHS_IN_YEAR
    # The model stores amounts as float32. A yearly amount of $131,072 or more
    # may have lost cents before it gets here. So may a smaller one that the
    # model adds up from parts, such as dividends, interest, pensions or Social
    # Security, or a supplied monthly total. Storing the rounded total can lose
    # a fraction of a cent again when large gains and losses offset each other.
    # Divide whole annual cents, so float32 noise cannot move an exact half
    # cent down. A loss is rounded like a gain of the same size.
    annual_cents = np.rint(np.abs(annual) * CENTS_PER_DOLLAR)
    monthly_cents = np.floor(annual_cents / MONTHS_IN_YEAR + 0.5)
    return np.sign(annual) * monthly_cents / CENTS_PER_DOLLAR


def sum_monthly_averages(person, period, supplied_total, sources):
    """Round each source's monthly average, then add the sources in float64."""
    # A supplied monthly total takes the place of its component sources.
    if has_input_for_period(person.simulation, supplied_total, period):
        sources = [supplied_total]
    total = np.zeros(person.count)
    for source in sources:
        total = total + monthly_average(person, source, period)
    return total
