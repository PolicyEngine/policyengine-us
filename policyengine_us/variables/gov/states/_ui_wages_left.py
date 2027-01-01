"""Check the wages left after a law takes some away from a base period.

Some state unemployment insurance laws take wages out of a later claim's base
period unless the claimant has earned enough since the earlier claim. Models
of those states take two records as direct inputs: the full base period and
the wages left. ui_wages_left_fit rejects a second record that taking wages
out of the first can't give. It guards against entry errors. It is not a
legal test, and a pair of records that passes need not be possible.

read_wages_left reads that second record. If its total is the full total, the law
took nothing away, and the full record supplies any other figure left blank.
infer_wages_left goes further, for states that count the quarters with wages. It fills
a blank figure if the entries settle what the claim pays.

Sort each record's quarters from most wages to least. Taking wages out can't
raise any place in that order: no quarter gains wages, so for every amount
the number of quarters above it can't rise. So the highest quarter, the
second highest and so on, their rest and the total can only fall or stay.

A record that carries over into a later year keeps these limits, because
PolicyEngine Core multiplies every amount by the same growth in incomes. Only
storing the amounts can break them, by a little. So sums are compared as
_ui_wage_records compares them: on the stored amounts, within three storage
roundings of each.
"""

import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import (
    _sum_test,
    nearest_cents,
)

# The most cents by which float64 can move a sum of amounts under $1 billion.
_NOISE = 1e-4


def read_wages_left(person, period, total, *others):
    """The wages left, in the order of the names: the total, then the others.

    The names are the inputs of the full base-period record. The wages left are in
    the inputs of the same names that end in "after_removal". Both must have the same
    dtype, so that equal amounts are stored alike and stay equal when they grow.

    A total left that equals the full total means that no wages were lost, so no
    other figure can have changed. One that is zero is then taken as blank, and the
    full record supplies it. Any other entry stays as it is, for ui_wages_left_fit and
    the state's own tests to check.

    Delaware stores these wages in single precision. Then two totals that differ by a
    cent or more can be stored alike
    if they are above $131,072, as entered or once grown. So can totals above $65,536
    that carry into a year in which incomes fell.
    """
    full_total = person(total, period)
    total_left = person(f"{total}_after_removal", period)
    nothing_lost = (total_left > 0) & (total_left == full_total)
    others_left = [
        np.where(nothing_lost & (left == 0), person(name, period), left)
        for name, left in (
            (name, person(f"{name}_after_removal", period)) for name in others
        )
    ]
    return [total_left, *others_left]


def infer_wages_left(
    person,
    period,
    total,
    high_quarter,
    quarters,
    gives_the_most,
    most_quarters_reduced=4,
):
    """The wages left: the total, the highest quarter and the number of quarters.

    total, high_quarter and quarters name the inputs of the full base-period record. The
    two in dollars must be in double precision, so that every cent counts, as entered or
    grown. A figure left at zero is taken as blank. The total itself always counts as
    entered. A blank one of the others is worked out where these facts allow:

    - If the total left is the full total, nothing was lost, and the full record
      supplies both.
    - The highest quarter can't have lost more than the total did. gives_the_most says
      whether a highest quarter is so large that a larger one would change nothing. If
      it still is after that loss, its exact amount doesn't matter. It then counts as
      the most it can be: the full record's, or less if the total left is too small for
      that quarter and a cent in each other one.
    - Two or more quarters have wages if the total left is more than the highest one.
      The number is then the most there can be, with a cent or more in each.
    - most_quarters_reduced is the number of quarters from which the law can take
      wages. The others are still there. If the total left is less than the full
      record's highest quarter, that quarter lost some, so one fewer can be gone.

    Otherwise the figure stays blank or the number of quarters is one, and the state's
    own tests refuse the claim. So a claim with both figures blank is refused if the
    total left is no more than the full record's highest quarter and that quarter may
    hold all of it. If the law can't reach enough quarters for that, it is not refused.
    """
    full_total = person(total, period)
    full_high = person(high_quarter, period)
    full_quarters = person(quarters, period)
    total_left = person(f"{total}_after_removal", period)
    high_left = person(f"{high_quarter}_after_removal", period)
    quarters_left = person(f"{quarters}_after_removal", period)

    lost = full_total - total_left
    is_entered = (total_left > 0) & (lost >= 0)
    nothing_lost = is_entered & (lost == 0)

    # Subtracting can leave a trace too little: $11,544.06 less six cents comes out just
    # below $11,544. The allowance makes up for that.
    least_high = np.clip(full_high - lost + _NOISE / 100, 0, full_high)
    high_is_reduced = (total_left < full_high) & (lost < full_high)
    least_quarters = full_quarters - most_quarters_reduced + high_is_reduced
    sure_quarters = np.where(quarters_left == 0, least_quarters, quarters_left)
    # A cent shrinks when incomes fall, so the lower limit has to hold here too.
    most_high = np.maximum(
        least_high,
        np.minimum(full_high, total_left - np.maximum(sure_quarters - 1, 0) / 100),
    )
    high_left = np.where(
        is_entered & (high_left == 0) & (nothing_lost | gives_the_most(least_high)),
        np.where(nothing_lost, full_high, most_high),
        high_left,
    )

    # A cent grows with incomes, so count the cents outside the highest quarter to the
    # nearest one, but at least one if there is anything.
    cents_outside = (total_left - high_left) * 100
    others = np.where(cents_outside > _NOISE, np.maximum(np.round(cents_outside), 1), 0)
    others = np.minimum(others, np.maximum(full_quarters - 1, 0))
    quarters_left = np.where(
        is_entered & (quarters_left == 0) & (high_left > 0),
        np.where(nothing_lost, full_quarters, 1 + others),
        quarters_left,
    )
    return total_left, high_left, quarters_left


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

    No named amount may rise, nor the total, nor the count. The wages outside
    the named quarters may not rise either, and must fall by at least a cent
    for each quarter that disappears from among them. If an amount is not in
    whole cents, the record grew, and half a cent is enough, because a cent
    shrinks when incomes fall.

    A real pair passes, as entered or grown, unless incomes fell and quarters
    that disappeared held only a cent or a few each. In exchange, a pair that is
    a cent off can pass once the full total is large enough for storage to
    explain the cent: from about $12,000 to $16,000, depending on how many
    quarters are named and on growth. If the amounts grew, this starts at about
    $5,000 to $8,000 when one quarter outside the named ones disappears, and at
    any size when two do. Larger amounts can be further off.
    """
    fits = nearest_cents(total_left) <= nearest_cents(total)
    amounts = {"total": total, "total_left": total_left}
    # Wages left outside the named quarters, less those in the full record.
    rise = {"total": -1, "total_left": 1}
    pairs = zip(highest_quarters, highest_quarters_left, strict=True)
    for place, (full, left) in enumerate(pairs):
        fits = fits & (nearest_cents(left) <= nearest_cents(full))
        amounts |= {f"full_{place}": full, f"left_{place}": left}
        rise |= {f"full_{place}": 1, f"left_{place}": -1}
    lost = 0
    if quarters is not None:
        named = len(highest_quarters)
        lost = np.maximum(quarters, named) - np.maximum(quarters_left, named)
        fits = fits & (quarters_left <= quarters)
    return fits & _sum_test(amounts)(extra_quarters=np.maximum(lost, 0), **rise)
