from fractions import Fraction

import numpy as np

# PolicyEngine Core stores every float variable as float32. Rounding a float32
# wage to the cent recovers its exact cents below $131,072, but above $131,072
# float32 cannot always distinguish adjacent cents: it stores both $150,000.23
# and $150,000.24 as $150,000.234375. The Montana UI variables therefore read
# each wage input as a range of whole cents: the cents float32 stores as that
# amount or, when float32 stores no whole cent as the amount (as for
# $31,000.004, which only happens below $131,072), the cents on either side.
# A wage record fails a consistency check only when no amounts
# in those ranges pass it, and each statutory test, the weekly benefit amount
# and the weeks of benefits take the amounts in those ranges that favor the
# claimant. For a whole-cent amount below $131,072 the range holds one amount,
# the exact cents.


def cent_range(amount):
    """Lowest and highest whole cents an amount can stand for, as Python
    integers so that no product overflows: the cents float32 stores as this
    amount or, when no whole cent is stored as it, the cents on either side."""
    stored = np.asarray(amount, dtype=np.float32)
    value = stored.astype(np.float64)
    # Float32 stores as this amount every number between the midpoints to its
    # neighbors; at a power of two the neighbor below is twice as close as the
    # one above. In cents each midpoint is 50 x the sum of the two values,
    # which float64 holds exactly.
    below = np.nextafter(stored, np.float32(-np.inf)).astype(np.float64)
    above = np.nextafter(stored, np.float32(np.inf)).astype(np.float64)
    low = np.ceil((value + below) * 50)
    high = np.floor((value + above) * 50)
    # With no whole cent between the midpoints, low is one above high: the
    # cents on either side.
    low, high = np.minimum(low, high), np.maximum(low, high)
    return (
        low.astype(np.int64).astype(object),
        high.astype(np.int64).astype(object),
    )


def decimal_fraction(value):
    """A parameter's decimal value as an exact fraction, such as 251/25,000
    for 0.01004, which a float holds only approximately."""
    return Fraction(str(float(value)))
