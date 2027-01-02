"""Parameter readings on the day a claim's benefit year began."""

import numpy as np

from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


def claim_start_dates(days, period):
    """Return the day each claim's benefit year began.

    Negative days count back from day one, with no day zero in the count.
    """
    first = np.datetime64(period.start.date)
    dates = benefit_year_start_dates(days, period)
    return np.where(days < 0, first + days.astype("timedelta64[D]"), dates)


def read_at_claim_start(person, period, parameters, earliest, read):
    """Return ``read`` of the parameters on the day each claim's benefit year began.

    An undated claim reads the period's first day.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.ndim(days) != 1:
        raise ValueError("Expected one benefit year start day per person.")
    days = np.asarray(days)
    if not days.any():
        return read(parameters(period))
    dates = np.maximum(claim_start_dates(days, period), np.datetime64(earliest))
    dates = np.where(days == 0, np.datetime64(period.start.date), dates)
    return read_at_dates(dates, parameters, read)


def meets_at_start(
    person,
    period,
    parameters,
    earliest,
    test,
    last_filing_day=0,
    maximum=None,
    filing_days=None,
):
    """Return ``test`` with the amounts of the day each claim's benefit year began.

    An undated claim keeps the ordinary variable, including any override.

    Where the law takes the amounts of the day the claim is filed, pass
    ``last_filing_day``, the number of days after the start on which a claim can
    still be filed, and ``maximum``, the name of the state's maximum in the
    parameter tree. Optional filing_days narrow the window to an actual date
    when it falls within the modeled window. If the possible filing
    days give different results, the claim keeps the January 1 result.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.ndim(days) != 1:
        raise ValueError("Expected one benefit year start day per person.")
    days = np.asarray(days)
    if not days.any():
        return test(parameters(period), True)
    dates = claim_start_dates(days, period)

    def meets_on(dates):
        dates = np.maximum(dates, np.datetime64(earliest))
        return read_at_dates(dates, parameters, lambda tree: test(tree, False))

    if last_filing_day:
        last = dates + np.timedelta64(last_filing_day, "D")
        if filing_days is not None:
            filed = claim_start_dates(filing_days, period)
            known = (
                (filing_days != 0)
                & (filing_days <= period.size_in_days)
                & (dates <= filed)
                & (filed <= last)
            )
            dates = np.where(known, filed, dates)
            last = np.where(known, filed, last)
    dated = meets_on(dates)
    keeps_january = days == 0
    if last_filing_day:
        keeps_january = keeps_january | (dated != meets_on(last))
        # A maximum can also change, and change back, between the two ends.
        tree = person.simulation.tax_benefit_system.parameters
        for value in tree.get_child(maximum).values_list:
            begins = np.datetime64(value.instant_str, "D")
            between = (dates < begins) & (begins < last)
            if between.any():
                on_change = meets_on(np.where(between, begins, dates))
                keeps_january = keeps_january | (dated != on_change)
    if not keeps_january.any():
        return dated
    return np.where(keeps_january, test(parameters(period), True), dated)
