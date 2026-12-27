from fractions import Fraction

import numpy as np

# PolicyEngine Core stores float variables as float32. Montana UI reads every
# wage once, as the nearest cent of that stored value. Float32 represents every
# cent below $131,072, but not above it: for example, it stores $150,000.23 and
# $150,000.24 alike. At $262,144 the reading can be within 2.0625 cents of the
# entered amount; at $1,048,576, within 6.75 cents; and at $4,194,304, within
# 25.5 cents. An amount containing a fraction of a cent is rounded to the
# nearest cent. Consequently, a record exactly on a ratio-table line can land
# on its neighbouring line, and a statutory floor calculation can land one
# dollar either side of the exact-real-number result. The consistency gate
# allows each identity the error that this float32 reading can introduce, and
# no more.


def nearest_cents(amount):
    """Read a stored float32 dollar amount once, as nearest whole cents."""
    stored = np.asarray(amount, dtype=np.float32).astype(np.float64)
    return np.round(stored * 100).astype(np.int64).astype(object)


def rounding_bound_cents(amount):
    """Maximum cent error allowed when reading a stored float32 amount."""
    stored = np.asarray(amount, dtype=np.float32)
    return 0.5 + 50 * np.abs(np.spacing(stored).astype(np.float64))


def wage_record_checks(base_period_wages, high_quarter_wages, second_wages):
    """Check each person's nearest-cent wages against a four-quarter record.

    Returns two masks. all_three requires H > 0, 0 <= S <= H, H + S <= B and
    B <= H + 3S. base_and_high requires H > 0, H <= B and B <= 4H. Each
    inequality L <= R passes when L - R is at most the floor of the sum of
    |coefficient| x rounding_bound_cents over the inputs it reads.
    """
    base = nearest_cents(base_period_wages)
    high = nearest_cents(high_quarter_wages)
    second = nearest_cents(second_wages)
    base_error = rounding_bound_cents(base_period_wages)
    high_error = rounding_bound_cents(high_quarter_wages)
    second_error = rounding_bound_cents(second_wages)
    all_three = (
        (high >= 1)
        & (second >= 0)
        & (second - high <= np.floor(second_error + high_error))
        & (high + second - base <= np.floor(high_error + second_error + base_error))
        & (
            base - high - 3 * second
            <= np.floor(base_error + high_error + 3 * second_error)
        )
    )
    base_and_high = (
        (high >= 1)
        & (high - base <= np.floor(high_error + base_error))
        & (base - 4 * high <= np.floor(base_error + 4 * high_error))
    )
    return all_three, base_and_high


def wage_record_fits(base_period_wages, high_quarter_wages, second_wages):
    """The consistency test for eligibility and duration, chosen per person.

    A person whose second quarter reads as a positive amount is checked on all
    three inputs. A person whose second quarter reads as zero, its default, is
    checked on base-period and high-quarter wages alone, so a caller who
    supplies only those two gets the same result whatever other people in the
    simulation supply.
    """
    all_three, base_and_high = wage_record_checks(
        base_period_wages, high_quarter_wages, second_wages
    )
    return np.where(nearest_cents(second_wages) > 0, all_three, base_and_high)


def decimal_fraction(value):
    """Return a parameter decimal as an exact fraction."""
    return Fraction(str(float(value)))
