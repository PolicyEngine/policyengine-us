"""Compare dollar amounts after float32 storage and monthly division.

Annual amounts divided by twelve can miss an exact limit by a few float32
steps. Compare in float64, allowing half a cent or two steps at the larger
magnitude. Rounding propagates NaN and all comparisons with NaN are false.
"""

import numpy as np

__all__ = [
    "to_cents",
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


def _bounds(amount, limit):
    amount = np.asarray(amount, dtype=np.float64)
    limit = np.asarray(limit, dtype=np.float64)
    magnitude = np.maximum(np.abs(amount), np.abs(limit))
    # frexp gives an exponent one above the leading bit. A float32 has
    # 24 significant bits. Keep infinite limits unchanged.
    exponent = np.frexp(magnitude)[1]
    margin = np.maximum(0.005, np.ldexp(1.0, exponent - 23))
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
