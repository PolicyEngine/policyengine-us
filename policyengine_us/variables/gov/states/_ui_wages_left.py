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
storing the amounts can break them, by a little. The two records can even store
the same grown amount differently, because some states keep the wages left in
double precision and the full record in single. So sums, and one amount against
another, are compared as _ui_wage_records compares sums: on the stored amounts,
within three storage roundings of each.
"""

import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import (
    _stored_cents,
    _sum_test,
    nearest_cents,
)


def _has_fraction_of_a_cent(amount):
    """Whether an amount is not in whole cents, so the record grew.

    Single precision hides this for many amounts above about $30,000. Double precision
    shows it.
    """
    amount = np.asarray(amount)
    if amount.dtype == np.float64:
        cents = amount * 100
        return np.abs(cents - np.round(cents)) > 1e-4
    return _stored_cents(amount)[2]


def _any_grown(amounts):
    grown = False
    for amount in amounts:
        grown = grown | _has_fraction_of_a_cent(amount)
    return grown


def _stays_or_falls(full, left, grown):
    """Whether an amount left is no more than the full one.

    Whole cents compare exactly. Storage can explain a small rise only if the record
    grew, or if the amount is too large for single precision to hold its cents.
    """
    rise = _sum_test({"full": full, "left": left})
    loses_cents = _stored_cents(full)[1] >= 0.5
    return (nearest_cents(left) <= nearest_cents(full)) | (
        (grown | loses_cents) & rise(left=1, full=-1)
    )


def read_wages_left(person, period, total, *others):
    """The wages left, in the order of the names: the total, then the others.

    The names are the inputs of the full base-period record. The wages left are in
    the inputs of the same names that end in "after_removal".

    A total left that is the full total means that no wages were lost, so no other
    figure can have changed. One that is zero is then taken as blank, and the full
    record supplies it. Any other entry stays as it is, the total left included, for
    ui_wages_left_fit and the state's own tests to check.
    """
    full_total = person(total, period)
    total_left = person(f"{total}_after_removal", period)
    full_others = [person(name, period) for name in others]
    entered = [person(f"{name}_after_removal", period) for name in others]
    nothing_lost = _is_full_total(
        full_total,
        total_left,
        _any_grown((full_total, total_left, *full_others, *entered)),
    )
    others_left = [
        np.where(nothing_lost & (left == 0), full, left)
        for full, left in zip(full_others, entered, strict=True)
    ]
    return [total_left, *others_left]


def _is_full_total(full_total, total_left, grown):
    """Whether the total left is the full total, as the two inputs are stored.

    Two equal totals are stored as the same single-precision amount. Up to $131,072 no
    other whole-cent total is. Growth keeps them equal if both inputs are in single
    precision. If the total left is in double precision, the full one can end up to two
    steps of single precision away from it. A grown total that happens to be in whole
    cents shows no growth, so it can miss the full one.
    """
    total_left = np.asarray(total_left)
    single = np.asarray(full_total, dtype=np.float32)
    same = total_left.astype(np.float32) == single
    if total_left.dtype == np.float64:
        distance = np.abs(total_left - single.astype(np.float64))
        same = same | (grown & (distance <= 2 * np.spacing(np.abs(single))))
    return (nearest_cents(total_left) > 0) & same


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
    quarters are named and on growth. An amount that is a cent too high by itself
    passes only if the record grew and the amount is about $33,000 or more, or if it
    is above $131,072. If the amounts grew, this starts at about
    $5,000 to $8,000 when one quarter outside the named ones disappears, and at
    any size when two do. Larger amounts can be further off.
    """
    named_amounts = (*highest_quarters, *highest_quarters_left)
    grown = _any_grown((total, total_left, *named_amounts))
    fits = _stays_or_falls(total, total_left, grown)
    amounts = {"total": total, "total_left": total_left}
    # Wages left outside the named quarters, less those in the full record.
    rise = {"total": -1, "total_left": 1}
    pairs = zip(highest_quarters, highest_quarters_left, strict=True)
    for place, (full, left) in enumerate(pairs):
        fits = fits & _stays_or_falls(full, left, grown)
        amounts |= {f"full_{place}": full, f"left_{place}": left}
        rise |= {f"full_{place}": 1, f"left_{place}": -1}
    lost = 0
    if quarters is not None:
        named = len(highest_quarters)
        lost = np.maximum(quarters, named) - np.maximum(quarters_left, named)
        fits = fits & (quarters_left <= quarters)
    return fits & _sum_test(amounts)(extra_quarters=np.maximum(lost, 0), **rise)
