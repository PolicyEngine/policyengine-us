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
