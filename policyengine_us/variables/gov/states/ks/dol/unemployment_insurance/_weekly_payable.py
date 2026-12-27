import numpy as np


def weeks_behind(paid, full, reduced):
    """Return how many weeks paid an amount, if each paid the full or the reduced one.

    They are all reduced weeks if the amount is a multiple of the reduced payment.
    Otherwise as few of them are reduced as the amount allows. If no such weeks give the
    amount, return the fewest weeks that can have paid it.
    """
    weeks = np.ceil(paid / full)
    for reduced_weeks in range(26, -1, -1):
        rest = paid - reduced_weeks * reduced
        fits = (rest >= 0) & (rest % full == 0)
        weeks = np.where(fits, reduced_weeks + rest / full, weeks)
    return np.where(paid % reduced == 0, paid / reduced, weeks)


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
