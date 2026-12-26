"""Claim-date parameter readings for later benefit years."""

import numpy as np

from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


def meets_at_start(person, period, parameters, earliest, test, by_filing_day=False):
    """Return ``test`` with the amounts of the day each claim's benefit year began.

    An undated claim keeps the ordinary variable, including any override.

    Set ``by_filing_day`` where the law takes the amounts of the day the claim is
    filed. The benefit year begins on the Sunday of that week, so any day of the
    week can be the filing day. If the first and the last give different results,
    the inputs can't tell them apart, and the claim keeps the January 1 result.
    """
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

    def meets_on(dates):
        dates = np.maximum(dates, np.datetime64(earliest))
        return read_at_dates(dates, parameters, lambda tree: test(tree, False))

    dated = meets_on(dates)
    keeps_january = days == 0
    if by_filing_day:
        end_of_week = meets_on(dates + np.timedelta64(6, "D"))
        keeps_january = keeps_january | (dated != end_of_week)
    if not keeps_january.any():
        return dated
    return np.where(keeps_january, test(parameters(period), True), dated)
