import numpy as np


def cents(amount):
    """Dollars as whole cents in float64, where sums and comparisons are exact.

    Float32 stores few amounts in cents exactly, so sums of payments that come
    to $28,000.00 can miss it. The nearest cent of a stored amount recovers
    every whole-cent amount below $131,072.
    """
    return np.round(np.asarray(amount, dtype=np.float64) * 100)
