import numpy as np


def weekly_payable(weekly_benefit_amount, gross_weekly_earnings, disregard_rate):
    """Kansas's pay for one week out of work with these earnings.

    Earnings above the disregarded share of the weekly benefit amount come off it, and
    any fraction of a dollar is dropped (K.S.A. 44-704(f)). It is zero for earnings of
    the weekly benefit amount or more.
    """
    reduction = np.maximum(
        gross_weekly_earnings - disregard_rate * weekly_benefit_amount, 0
    )
    # K.S.A. 44-703(m) limits partial unemployment to earnings below WBA.
    return np.where(
        gross_weekly_earnings < weekly_benefit_amount,
        np.floor(np.maximum(weekly_benefit_amount - reduction, 0)),
        0,
    )


def fewest_weeks_paid(amount, full, reduced, max_weeks):
    """Return the fewest weeks that can have paid ``amount``.

    Each week paid ``full`` or, with earnings, ``reduced``, which is never more. If no
    number of such weeks up to ``max_weeks`` gives exactly the amount, this is the number
    of full payments it takes, rounded up.
    """
    fewest = np.ceil(amount / full)
    # The more reduced weeks an amount has, the more weeks it takes in all. So count
    # them down, and the last fit has the fewest weeks.
    for reduced_weeks in range(int(np.max(max_weeks, initial=0)), -1, -1):
        paid_reduced = reduced_weeks * reduced
        full_weeks = np.round((amount - paid_reduced) / full)
        weeks = full_weeks + reduced_weeks
        is_exact = np.abs(full_weeks * full + paid_reduced - amount) < 0.01
        fits = is_exact & (full_weeks >= 0) & (weeks <= max_weeks)
        fewest = np.where(fits, weeks, fewest)
    return fewest
