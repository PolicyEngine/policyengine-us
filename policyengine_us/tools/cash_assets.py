import numpy as np

CENTS = 100


def in_cents(amount):
    """Stored dollar amounts in cents, to the whole cent that each can stand for.

    An amount stands for a whole cent if single precision stores both as the same
    number. Any other amount, such as an uprated balance, keeps its fraction.
    """
    exact = amount.astype(np.float64) * CENTS
    whole = np.rint(exact)
    is_whole = (whole / CENTS).astype(np.float32) == amount.astype(np.float32)
    return np.where(is_whole, whole, exact)


def cash_assets_without(spm_unit, year, excluded, accounts):
    """The unit's cash assets in dollars, without those of its excluded members.

    `accounts` lists the person-level variables that `spm_unit_cash_assets` adds
    up. A total entered for the whole unit has no owner, so it counts in full,
    less the accounts that the excluded members list as their own.
    """
    person = spm_unit.members
    own = np.zeros(person.count, dtype=np.float64)
    for account in accounts:
        own = own + in_cents(person(account, year))
    everybody = spm_unit.sum(own)
    stored = spm_unit("spm_unit_cash_assets", year)
    # Single precision can store the total a fraction of a cent off, so taking an
    # exact amount from it would leave a family at the limit just above it. If the
    # stored total is the sum of the members' accounts, use the exact sum.
    is_sum = (everybody / CENTS).astype(stored.dtype) == stored
    total = np.where(is_sum, everybody, in_cents(stored))
    return np.maximum(total - spm_unit.sum(own * excluded), 0) / CENTS
