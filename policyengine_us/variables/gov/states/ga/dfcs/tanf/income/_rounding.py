import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR


CENTS_PER_DOLLAR = 100


def normalize_monthly_income(amount: np.ndarray) -> np.ndarray:
    """Recover annual cents while preserving fractions of a cent per month."""
    scale = MONTHS_IN_YEAR * CENTS_PER_DOLLAR
    return np.rint(amount.astype(np.float64) * scale) / scale


def round_net_income(amount: np.ndarray) -> np.ndarray:
    """Round to whole dollars, with 50 cents rounded up (DFCS §1605)."""
    return np.floor(normalize_monthly_income(amount) + 0.5)
