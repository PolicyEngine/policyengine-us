from fractions import Fraction

import numpy as np

# PolicyEngine Core stores every float variable as float32. Rounding a float32
# wage to the cent recovers its exact cents below $131,072, but above $131,072
# float32 cannot always distinguish adjacent cents: it stores both $150,000.23
# and $150,000.24 as $150,000.234375. The Montana UI variables therefore read
# each wage input as the range of whole cents float32 cannot tell apart from
# the stored value. A wage record fails a consistency check only when no
# amounts in those ranges pass it, and each statutory test, the weekly benefit
# amount and the weeks of benefits take the amounts in those ranges that favor
# the claimant. Below $131,072 each range holds one amount, the exact cents.


def cent_range(amount):
    """Lowest and highest whole cents that float32 stores as this amount,
    as Python integers so that no product overflows."""
    stored = np.asarray(amount, dtype=np.float32)
    cents = stored.astype(np.float64) * 100
    # A stored float32 lies within half its spacing of the amount entered.
    half_spacing = np.spacing(np.abs(stored)).astype(np.float64) * 50
    low = np.ceil(cents - half_spacing).astype(np.int64).astype(object)
    high = np.floor(cents + half_spacing).astype(np.int64).astype(object)
    return low, high


def decimal_fraction(value):
    """A parameter's decimal value as an exact fraction, such as 251/25,000
    for 0.01004, which a float holds only approximately."""
    return Fraction(str(float(value)))
