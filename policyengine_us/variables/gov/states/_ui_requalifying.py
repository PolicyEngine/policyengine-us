"""Claim-date parameter readings for later benefit years."""

import numpy as np

from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


def meets_at_start(person, period, parameters, earliest, test):
    """Keep the ordinary variable (including any override) for undated claims."""
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.ndim(days) != 1:
        raise ValueError("Expected one benefit year start day per person.")
    dates = benefit_year_start_dates(days, period)
    days = np.asarray(days)
    if not days.any():
        return test(parameters(period), True)

    # Negative days count back from day one, with no day zero in the count.
    first = np.datetime64(period.start.date)
    dates = np.where(days < 0, first + days.astype("timedelta64[D]"), dates)
    dates = np.maximum(dates, np.datetime64(earliest))
    dated = read_at_dates(dates, parameters, lambda tree: test(tree, False))
    if days.all():
        return dated
    return np.where(days == 0, test(parameters(period), True), dated)
