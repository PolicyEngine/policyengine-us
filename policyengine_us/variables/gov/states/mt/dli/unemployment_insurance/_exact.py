from fractions import Fraction

import numpy as np

# PolicyEngine Core stores float variables as float32. Montana UI reads every
# wage once, as the nearest cent of that stored value. Float32 represents every
# cent below $131,072, but not above it: for example, it stores $150,000.23 and
# $150,000.24 alike. At $262,144 the reading can be within 2.0625 cents of the
# entered amount; at $1,048,576, within 6.75 cents; and at $4,194,304, within
# 25.5 cents. An amount containing a fraction of a cent is rounded to the
# nearest cent. Consequently, a record exactly on a ratio-table line can land
# on its neighbouring line, and a statutory floor calculation can land one
# dollar either side of the exact-real-number result. The consistency gate
# allows each identity the error that this float32 reading can introduce, and
# no more.


def nearest_cents(amount):
    """Read a stored float32 dollar amount once, as nearest whole cents."""
    stored = np.asarray(amount, dtype=np.float32).astype(np.float64)
    return np.round(stored * 100).astype(np.int64).astype(object)


def rounding_bound_cents(amount):
    """Maximum cent error allowed when reading a stored float32 amount."""
    stored = np.asarray(amount, dtype=np.float32)
    return 0.5 + 50 * np.abs(np.spacing(stored).astype(np.float64))


def decimal_fraction(value):
    """Return a parameter decimal as an exact fraction."""
    return Fraction(str(float(value)))
