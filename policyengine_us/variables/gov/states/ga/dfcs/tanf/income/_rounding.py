import numpy as np


def drop_fractional_cents(amount, deduction=0):
    cents = amount.astype(np.float64) * 100
    nearest_cent = np.rint(cents)
    # Recover exact cents stored in Core's floating-point dollar arrays.
    exact_cent = amount == (nearest_cent / 100).astype(amount.dtype)
    cents = np.where(exact_cent, nearest_cent, cents)
    return np.trunc(cents - deduction * 100) / 100


def sum_converted_income(person, period, sources):
    return sum(drop_fractional_cents(person(source, period)) for source in sources)
