from policyengine_us.model_api import *


def fip_standard(size, max_size, schedule):
    capped_size = max_(1, min_(size, max_size)).astype(int)
    extra = max_(size - capped_size, 0)
    return where(size > 0, schedule.main[capped_size] + schedule.additional * extra, 0)


# Amounts are stored in single precision, so an exact tie can land a few
# storage steps to either side of a limit. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def storage_error(limit):
    """How far storage alone can move an amount near ``limit``."""
    steps = MAX_STORAGE_STEPS * np.spacing(np.asarray(limit, dtype=np.float32))
    return min_(steps.astype(np.float64), MAX_STORAGE_ERROR)


def is_below(income, limit):
    """Whether income is below a limit, without rounding either amount."""
    return limit - income.astype(np.float64) > storage_error(limit)
