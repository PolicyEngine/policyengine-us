import numpy as np

# Yearly amounts in whole cents give a monthly countable income that is a
# multiple of $0.000167. Half of that separates a real difference from the error
# of a stored 32-bit amount, which is usually below $0.00006 at these sizes.
HALF_THE_SMALLEST_DIFFERENCE = 0.00008


def storage_error(amount):
    """How far a stored amount of this size can be from the true one.

    One step between neighboring 32-bit numbers is larger from $1,024 up.
    """
    step = np.spacing(np.abs(amount).astype(np.float32))
    return np.maximum(step, HALF_THE_SMALLEST_DIFFERENCE)
