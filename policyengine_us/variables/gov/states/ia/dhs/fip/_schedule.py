from policyengine_us.model_api import *


def fip_standard(size, max_size, schedule):
    capped_size = max_(1, min_(size, max_size)).astype(int)
    extra = max_(size - capped_size, 0)
    # Look up one amount for each size, not one by name for every home: the income
    # tests ask for a standard some 250 times a month.
    sizes = np.arange(1, np.max(capped_size, initial=1) + 1)
    main = schedule.main[sizes][capped_size - 1]
    return where(size > 0, main + schedule.additional * extra, 0)


# Amounts are stored in single precision, so an exact tie can land a few
# storage steps to either side of a limit. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def storage_error(limit):
    """How far storage alone can move an amount near ``limit``."""
    steps = MAX_STORAGE_STEPS * np.spacing(np.asarray(limit, dtype=np.float32))
    return min_(steps.astype(np.float64), MAX_STORAGE_ERROR)


def monthly_amount(person, source, period):
    """One entered source a month, cut to cents before anything is added to it.

    The yearly amount is read to the nearest cent, which takes out the storage
    error, and a twelfth of it loses its third digit (441-41.27(9)"d").
    """
    yearly = person(source, period.this_year).astype(np.float64)
    return np.trunc(np.rint(yearly * 100) / MONTHS_IN_YEAR) / 100


def drop_third_digit(amount):
    """Cut a monthly amount to cents, as rule 441-41.27(9)"d" says.

    Yearly entries give monthly amounts in twelfths of a cent. The nearest
    twelfth undoes the storage error before the rest of the cent is dropped.
    """
    twelfths = np.rint(amount.astype(np.float64) * 100 * MONTHS_IN_YEAR)
    return np.trunc(twelfths / MONTHS_IN_YEAR) / 100


def share_of(amount, rate):
    """A percentage of an amount, with the third digit dropped.

    Rounding to a hundredth of a cent first takes out the storage error.
    """
    return np.trunc(np.round(amount * rate * 100, 2)) / 100


def is_below(income, limit):
    """Whether income is below a limit, without rounding either amount."""
    return limit - income.astype(np.float64) > storage_error(limit)


def within_limit(income, limit):
    """Whether income is no higher than a limit, without rounding either amount."""
    return income.astype(np.float64) - limit <= storage_error(limit)


def whole_dollar_grant(standard, income, minimum):
    """What income leaves of a standard: whole dollars, and 0 below the minimum.

    Only the storage error of the amounts is allowed for, so that a grant of
    exactly $10 stays $10.
    """
    deficit = standard - income.astype(np.float64)
    grant = np.floor(clip(deficit + storage_error(standard), 0, standard))
    return where(grant >= minimum, grant, 0)
