"""Check the wages left after a law takes some away from a base period.

Some state unemployment insurance laws take wages out of a later claim's base
period unless the claimant has earned enough since the earlier claim. Models
of those states take two records as direct inputs: the full base period and
the wages left. ui_wages_left_fit rejects a second record that taking wages
out of the first can't give. It guards against entry errors. It is not a
legal test, and a pair of records that passes need not be possible.

read_wages_left reads that second record. If its total is the full total, the law
took nothing away, and the full record supplies any other figure left blank.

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


def read_wages_left(person, period, total, *others, in_single_precision=False):
    """The wages left, in the order of the names: the total, then the others.

    The names are the inputs of the full base-period record. The wages left are in
    the inputs of the same names that end in "after_removal". Both must have the same
    dtype, so that equal amounts are stored alike and stay equal when they grow.

    A total left that equals the full total means that no wages were lost, so no
    other figure can have changed. One that is zero is then taken as blank, and the
    full record supplies it. Any other entry stays as it is, for ui_wages_left_fit and
    the state's own tests to check.

    In single precision, two totals that differ by a cent or more can be stored alike
    if they are above $131,072, as entered or once grown. So can totals above $65,536
    that carry into a year in which incomes fell. In D.C., Delaware and Kansas that is
    enough: with so much pay a few cents can't move a claimant, unless they were a
    whole quarter. one_quarter_may_be_left catches that where the number of
    quarters counts. It needs every cent, so D.C. and Kansas store the wages in double
    precision and ask for the comparison in_single_precision.
    """
    full_total = person(total, period)
    total_left = person(f"{total}_after_removal", period)
    if in_single_precision:
        same_total = np.float32(total_left) == np.float32(full_total)
    else:
        same_total = total_left == full_total
    nothing_lost = (total_left > 0) & same_total
    others_left = [
        np.where(nothing_lost & (left == 0), person(name, period), left)
        for name, left in (
            (name, person(f"{name}_after_removal", period)) for name in others
        )
    ]
    return [total_left, *others_left]


def one_quarter_may_be_left(total_left, high_quarter_left, quarters_left_entered):
    """Whether the number of quarters left is blank and may be one.

    total_left and high_quarter_left are what read_wages_left gives, in double
    precision. It doesn't see that a quarter of a few cents was lost from a total above
    $131,072, so a blank number of quarters still counts that quarter. But if the total
    left is no more than the highest quarter, that quarter may hold all of it.
    """
    return (quarters_left_entered == 0) & (total_left <= high_quarter_left)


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
