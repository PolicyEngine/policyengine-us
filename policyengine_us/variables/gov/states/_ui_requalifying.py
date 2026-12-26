"""Claim-date parameter readings for later benefit years."""

import numpy as np

from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


def meets_at_start(
    person, period, parameters, earliest, test, *, partial_earnings=None
):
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
    # A lower claim rate can leave very little after a weekly earnings
    # deduction. Opening a previously denied partial claim at the annual
    # rate can then overpay by more than the entire benefit due. Keep
    # the annual result for these continuing claims until payments also
    # use claim rates. A higher dated threshold still applies.
    if partial_earnings is not None and (days < 0).any():
        annual = test(parameters(period), True)
        continuing_partial = (days < 0) & (partial_earnings > 0)
        dated = dated & (~continuing_partial | annual)
        return np.where(days == 0, annual, dated)
    if days.all():
        return dated
    return np.where(days == 0, test(parameters(period), True), dated)
