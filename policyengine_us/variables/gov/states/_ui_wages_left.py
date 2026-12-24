"""Check the wages left after a law takes some away from a base period.

Some state unemployment insurance laws take wages out of a later claim's base
period unless the claimant has earned enough since the earlier claim. Models
of those states take two records as direct inputs: the full base period and
the wages left. ui_wages_left_fit rejects a second record that taking wages
out of the first can't give. It guards against entry errors. It is not a
legal test, and a pair of records that passes need not be possible.

Sort each record's quarters from most wages to least. Taking wages out can't
raise any place in that order: no quarter gains wages, so for every amount
the number of quarters above it can't rise. So the highest quarter, the
second highest and so on, their rest and the total can only fall or stay.
"""

import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    reading_error_cents,
)

# Amounts that carry over to a later year have fractions of a cent and are
# each rounded when stored, so equal falls can differ by some cents.
ROUNDING_ALLOWANCE_CENTS = 100


def storage_error_cents(*amounts):
    """The most cents that storage can move a sum or difference of dollar amounts.

    Three times each amount's reading error: once for storing the amount, and up to
    twice for storing the one entered, if it then grew with incomes into a later
    year. Its error grows with it, to less than twice that of the result.
    """
    return 3 * sum(reading_error_cents(amount) for amount in amounts)


def ui_wages_left_fit(
    total,
    total_left,
    highest_quarters,
    highest_quarters_left,
    quarters=None,
    quarters_left=None,
):
    """Whether the wages left could come from the full base-period record.

    highest_quarters and highest_quarters_left are tuples of the same length:
    the highest quarter's wages, then the second highest and so on, as far as
    the state's inputs go. quarters and quarters_left count the quarters with
    wages, where the state asks for them.

    Single precision does not hold every cent above $131,072, and at $16.8
    million it holds only even dollars. So the comparison of the total with
    the named quarters also allows for storage_error_cents of each amount. Below
    $131,072 that is nothing.
    """
    falls = [
        nearest_cents(full) - nearest_cents(left)
        for full, left in zip(highest_quarters, highest_quarters_left, strict=True)
    ]
    total_fall = nearest_cents(total) - nearest_cents(total_left)
    rest_fall = total_fall - sum(falls)
    amounts = (total, total_left, *highest_quarters, *highest_quarters_left)
    storage_error = storage_error_cents(*amounts)
    fits = total_fall >= 0
    for fall in falls:
        fits = fits & (fall >= 0)
    if quarters is None:
        return fits & (rest_fall >= -ROUNDING_ALLOWANCE_CENTS - storage_error)
    # A quarter that disappears from the rest had at least a cent.
    named = len(falls)
    rest_lost = np.maximum(quarters, named) - np.maximum(quarters_left, named)
    least_rest_fall = np.where(rest_lost > 0, rest_lost, -ROUNDING_ALLOWANCE_CENTS)
    return (
        fits
        & (quarters >= quarters_left)
        & (rest_fall >= least_rest_fall - storage_error)
    )
