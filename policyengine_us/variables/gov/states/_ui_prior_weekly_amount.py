"""Weekly benefit amounts for successive UI benefit years."""

import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    SHORTEST_BENEFIT_YEAR_DAYS,
)
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


def highest_prior_maximum(maximum, year):
    """The highest maximum of a prior benefit year that began before the year.

    That is every prior one for a claim of the year, except one 52 weeks before a claim
    of December 31, or of December 30 in a leap year. highest_possible_prior_maximum
    covers those.
    """
    # Each schedule in these states lasts through at least one December 31.
    # This includes Nevada's July increases. Keep older peaks after a cut.
    highest = None
    while (value := maximum(f"{year - 1}-12-31")) is not None:
        highest = value if highest is None else max(highest, value)
        year -= 1
    # The system extends the first value back to the first modeled January.
    return maximum(f"{year}-01-01") if highest is None else highest


def highest_possible_prior_maximum(maximum, year, start_day):
    """The highest maximum that a prior benefit year can have had, by the start day.

    It began 52 weeks or more before the claim. That is almost always in an earlier
    calendar year, but January 1 and December 31, 2023 were 52 weeks apart. Zero counts
    as January 1, and a negative day counts back from it.
    """
    days = np.asarray(start_day)
    january_1, december_31 = (
        np.datetime64(f"{year}-01-01"),
        np.datetime64(f"{year}-12-31"),
    )
    days_after = np.where(days < 0, days, np.maximum(days, 1) - 1)
    start = np.minimum(january_1 + days_after.astype("timedelta64[D]"), december_31)
    latest_prior_start = start - np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    prior_years = latest_prior_start.astype("datetime64[Y]").astype(int) + 1970
    highest = np.zeros(days.shape)
    for prior_year in np.unique(prior_years):
        value = highest_prior_maximum(maximum, int(prior_year) + 1)
        highest = np.where(prior_years == prior_year, value, highest)
    return highest


def meets_prior_amount_test(
    pay, multiple, prior, maximum, year, new=None, start_day=None
):
    """With no reported amount, require enough pay for every possible prior award.

    A negative start day says that the claim began last year, so it may have used up
    its benefits. With no reported amount, such a claim fails the test. In Utah, which
    passes the new claim's amount, its start day sets the highest possible prior award,
    so the test is the same as it was last year.
    """
    if new is None:
        ceiling = highest_prior_maximum(maximum, year)
        if start_day is not None:
            ceiling = np.where(start_day < 0, 0, ceiling)
    else:
        ceiling = highest_possible_prior_maximum(maximum, year, start_day)
        ceiling = np.minimum(ceiling, new)
        prior = np.minimum(prior, new)

    pay_cents = whole_cents(pay)
    ceiling_cents = whole_cents(ceiling)
    sufficient = (ceiling_cents > 0) & reaches_multiple(
        pay_cents, multiple, ceiling_cents
    )
    # Keep the existing rounding order for reported amounts, including
    # fractional cents. Round once after multiplying.
    threshold = whole_cents(prior.astype(np.float64) * multiple)
    reported = (threshold > 0) & (pay_cents >= threshold)
    return np.where(prior == 0, sufficient, reported)
