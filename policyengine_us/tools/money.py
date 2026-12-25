"""Compare and round dollar amounts after float32 storage.

The four comparisons treat differences within half a cent or half a
float32 step at the larger magnitude, whichever is greater, as ties.
The margin is $0.005 below $131,072, about $0.008 up to $262,144 and
$0.016 up to $524,288. It reaches $0.03 at $1 million and $0.50 at
$10 million.
For limits with a fraction of a cent, compare annual amounts or compare
cents directly. Comparisons with NaN are false. Rounding preserves NaN.

Use the whole-dollar helpers only for rules that work in cents. Rounding
to cents first discards real fractions of a cent. For example, 30% of
$1,234.99 is $370.497, so round_half_up_to_dollar returns $371.
"""

import numpy as np

__all__ = [
    "to_cents",
    "round_down_to_cents",
    "round_up_to_cents",
    "at_most",
    "below",
    "at_least",
    "above",
    "truncate_to_dollar",
    "round_up_to_dollar",
    "round_half_up_to_dollar",
]


def to_cents(amount):
    """Return float64 dollars rounded to cents, ties away from zero.

    Below $16,384, recover decimal ties such as float32(1.005) by storing
    the half-cent boundary at the same precision. At higher magnitudes
    this can mistake addition error for a tie. At $40,000 the stored
    midpoint is just one float32 step above a whole dollar. From $16,384
    onward, round the stored amount to the nearest cent in float64.
    """
    raw = np.asarray(amount)
    magnitude = np.abs(raw.astype(np.float64))
    cents = np.floor(magnitude * 100)
    midpoint = (cents + 0.5) / 100
    if raw.dtype == np.float32:
        midpoint = np.where(magnitude < 16_384, midpoint.astype(np.float32), midpoint)
    rounded = cents + (magnitude >= midpoint)
    return np.copysign(rounded / 100, raw)


def round_down_to_cents(limit):
    """Drop a float64 limit's fraction of a cent, for "at most" and "more than".

    A millionth of a cent absorbs float64 noise, so 27,320 x 1.85 stays
    $50,542.00. Work the limit out in the formula because a stored float32
    limit can lose its fraction of a cent.
    """
    return np.floor(np.asarray(limit, dtype=np.float64) * 100 + 1e-6) / 100


def round_up_to_cents(limit):
    """Round a float64 limit up to a cent, for "less than" and "at least"."""
    return np.ceil(np.asarray(limit, dtype=np.float64) * 100 - 1e-6) / 100


def _bounds(amount, limit):
    amount = np.asarray(amount, dtype=np.float64)
    limit = np.asarray(limit, dtype=np.float64)
    magnitude = np.maximum(np.abs(amount), np.abs(limit))
    # frexp gives an exponent one above the leading bit. A float32 has
    # 24 significant bits. Keep infinite limits unchanged.
    exponent = np.frexp(magnitude)[1]
    # A stored amount is at most half a float32 step from the amount entered.
    # From $65,536 a cent over a whole-dollar limit is one step, so a margin
    # of a whole step would hide it.
    margin = np.maximum(0.005, np.ldexp(1.0, exponent - 25))
    return amount, limit - margin, limit + margin


def at_most(amount, limit):
    """Accept amounts below or within the margin of the limit."""
    value, _, upper = _bounds(amount, limit)
    return value <= upper


def below(amount, limit):
    """Require an amount strictly below the margin."""
    value, lower, _ = _bounds(amount, limit)
    return value < lower


def at_least(amount, limit):
    """Accept amounts above or within the margin of the limit."""
    value, lower, _ = _bounds(amount, limit)
    return value >= lower


def above(amount, limit):
    """Require an amount strictly above the margin."""
    value, _, upper = _bounds(amount, limit)
    return value > upper


def truncate_to_dollar(amount):
    """Truncate to whole dollars toward zero after rounding to cents."""
    return np.trunc(to_cents(amount))


def round_up_to_dollar(amount):
    """Round toward positive infinity after rounding to cents."""
    return np.ceil(to_cents(amount))


def round_half_up_to_dollar(amount):
    """Round to the nearest dollar after cents, ties away from zero."""
    value = to_cents(amount)
    return np.copysign(np.floor(np.abs(value) + 0.5), value)
