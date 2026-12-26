"""Weekly benefit amounts for successive UI benefit years."""

import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


def highest_prior_maximum(maximum, year):
    """A prior benefit year began before January 1, even for a December claim."""
    # Each schedule in these states lasts through at least one December 31.
    # This includes Nevada's July increases. Keep older peaks after a cut.
    highest = None
    while (value := maximum(f"{year - 1}-12-31")) is not None:
        highest = value if highest is None else max(highest, value)
        year -= 1
    # The system extends the first value back to the first modeled January.
    return maximum(f"{year}-01-01") if highest is None else highest


def meets_prior_amount_test(pay, multiple, prior, maximum, year, new=None):
    """With no reported amount, require enough pay for every possible prior award."""
    ceiling = highest_prior_maximum(maximum, year)
    if new is not None:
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
