import numpy as np

from policyengine_us.model_api import MONTHS_IN_YEAR


CENTS_PER_DOLLAR = 100


def truncate_monthly_amount(amount: np.ndarray) -> np.ndarray:
    """Drop fractions of a cent from a monthly income or expense (DFCS §1605)."""
    # Recover annual cents first so float32 conversion cannot turn an
    # exact monthly cent into a slightly smaller amount.
    scale = MONTHS_IN_YEAR * CENTS_PER_DOLLAR
    annual_cents = np.rint(amount.astype(np.float64) * scale)
    return np.trunc(annual_cents / MONTHS_IN_YEAR) / CENTS_PER_DOLLAR


def sum_monthly_sources(person, period, sources):
    """Convert each source separately before adding them (DFCS §1610)."""
    total = np.zeros(person.count)
    for source in sources:
        total = total + truncate_monthly_amount(person(source, period))
    return total


def round_net_income(amount: np.ndarray) -> np.ndarray:
    """Round to whole dollars, with 50 cents rounded up (DFCS §1605)."""
    return np.floor(truncate_monthly_amount(amount) + 0.5)
