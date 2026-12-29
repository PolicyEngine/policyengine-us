import numpy as np

CENTS = 100


def in_cents(amount):
    """Stored dollar amounts in cents, to the whole cent that each can stand for.

    Use whole cents only if they round-trip at the original storage precision.
    Other amounts, such as uprated balances, keep their fractions.
    """
    exact = amount.astype(np.float64) * CENTS
    whole = np.rint(exact)
    is_whole = (whole / CENTS).astype(amount.dtype) == amount
    return np.where(is_whole, whole, exact)


def cash_assets_without(spm_unit, year, excluded, accounts):
    """The unit's cash assets in dollars, without those of its excluded members.

    `accounts` lists the person-level variables that `spm_unit_cash_assets` adds
    up. A total entered for the whole unit has no owner, so it counts in full,
    less the accounts that the excluded members list as their own.
    """
    person = spm_unit.members
    own = np.zeros(person.count, dtype=np.float64)
    account_total = np.zeros(spm_unit.count, dtype=np.float64)
    for account in accounts:
        balance = person(account, year)
        own = own + in_cents(balance)
        # Mirror the dollar addition order of adds to identify derived totals.
        account_total = account_total + spm_unit.sum(balance)
    stored = spm_unit("spm_unit_cash_assets", year)
    # For a matching total, sum the included balances directly in cents.
    # Otherwise deduct only the excluded balances from the entered total.
    included = spm_unit.sum(own * ~excluded)
    remaining = in_cents(stored) - spm_unit.sum(own * excluded)
    return np.maximum(np.where(stored == account_total, included, remaining), 0) / CENTS
