import numpy as np


def round_or_tanf_amount(amount):
    """Remove single-precision noise from a monthly dollar amount.

    Income is entered in cents, and the 50% earned income deduction can leave
    half a cent, so amounts are rounded to a tenth of a cent.
    """
    return np.round(np.asarray(amount, dtype=np.float64), 3)


def or_tanf_standard(size, household_size, has_adult, p):
    """Monthly amount from the adult or the child-only chart in OAR 461-155-0030.

    The child-only chart ends with a 9+ group row and a 10+ household column.
    Where that chart has no amount, the adult chart applies, as it did before
    the child-only chart was modeled.
    """
    max_size = p.maximum_need_group_size
    adult_amount = (
        p.payment_standard.amount[np.clip(size, 1, max_size)]
        + np.maximum(size - max_size, 0) * p.payment_standard.additional_person
    )
    row = np.clip(size, 1, max_size - 1)
    column = np.clip(household_size, 2, max_size)
    child_only_amount = np.where(
        household_size >= 2, p.payment_standard.child_only_amount[row][column], 0
    )
    amount = np.where(
        has_adult | (child_only_amount == 0), adult_amount, child_only_amount
    )
    return np.where(size > 0, amount, 0)
