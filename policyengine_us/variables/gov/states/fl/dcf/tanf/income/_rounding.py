import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR, has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash.income._cents import cents


def monthly_cents(annual):
    # DCF 2420.0600. Round an exact half cent away from zero for either sign.
    annual_cents = cents(annual)
    magnitude = (np.abs(annual_cents) + MONTHS_IN_YEAR // 2) // MONTHS_IN_YEAR
    return np.sign(annual_cents) * magnitude


def monthly_average(person, source, period):
    """Return a source's monthly average to the nearest cent (DCF 2420.0600)."""
    return monthly_cents(person(source, period.this_year)) / 100


def sum_monthly_averages(person, period, supplied_total, sources):
    """Round each annual source separately, then add whole monthly cents."""
    # A supplied monthly total takes the place of its component sources.
    if has_input_for_period(person.simulation, supplied_total, period):
        return monthly_cents(person(supplied_total, period) * MONTHS_IN_YEAR) / 100
    total = np.zeros(person.count)
    for source in sources:
        total = total + monthly_cents(person(source, period.this_year))
    return total / 100
