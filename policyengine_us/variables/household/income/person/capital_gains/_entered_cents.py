import numpy as np

CENTS = 100


def entered_amount(amount):
    """A stored amount in double precision, as the whole cents it stands for.

    An amount that isn't stored from whole cents, such as one projected from an
    earlier year, stays as stored.
    """
    stored = amount.astype(np.float64)
    entered = np.round(stored * CENTS) / CENTS
    return np.where(entered.astype(amount.dtype) == amount, entered, stored)


def sum_of_entered_amounts(person, period, inputs):
    """The amount a person would have entered at once instead of in parts.

    This holds for the year of the entries. Core projects each input to later
    years on its own, so there the sum can be a cent off.

    Single precision stores 2,000.07 + 1,000.02 as 3,000.0898, but 3,000.09 as
    3,000.0901. The difference can put a household on the wrong side of an
    income limit, so the parts add up as entered.
    """
    amounts = [entered_amount(person(name, period)) for name in inputs]
    return sum(amounts)
