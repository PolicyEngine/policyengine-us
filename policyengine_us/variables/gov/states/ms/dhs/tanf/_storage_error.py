import numpy as np

# How far a stored total can be from the true amount, in steps between
# neighboring 32-bit numbers, and never more than half a cent.
MAX_STORAGE_STEPS = 4
HALF_A_CENT = 0.005


def storage_error(scale):
    """The error that amounts of this size can carry in 32-bit storage."""
    step = np.spacing(np.abs(np.asarray(scale)).astype(np.float32))
    return np.minimum(MAX_STORAGE_STEPS * step.astype(np.float64), HALF_A_CENT)


def is_at_most(amount, limit):
    """Whether an amount is at or under a limit, apart from storage error."""
    difference = np.asarray(amount, dtype=np.float64) - limit
    return difference <= storage_error(np.maximum(np.abs(amount), limit))


def drop_cents(amount, scale):
    """Drop the cents of an amount worked out from amounts of size `scale`."""
    return np.floor(np.asarray(amount, dtype=np.float64) + storage_error(scale))
