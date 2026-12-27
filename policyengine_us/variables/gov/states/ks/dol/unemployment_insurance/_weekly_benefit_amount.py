import numpy as np


def weekly_benefit_amount(high_quarter_wages, p):
    """Kansas's weekly benefit amount for one highest quarter's wages.

    p is the parameter node gov.states.ks.dol.unemployment_insurance.wba.
    """
    # Recover whole cents first. In single precision, 4.25% of $6,376.47, or
    # $270.999975, becomes $271.
    high_quarter_cents = np.round(high_quarter_wages.astype(np.float64) * 100)
    # The rate has four decimals, so rounding to six drops only float error.
    uncapped_amount = np.round(high_quarter_cents * p.rate, 6) / 100
    # K.S.A. 44-704(b): apply the bounds, then drop any fractional dollar.
    return np.floor(np.clip(uncapped_amount, p.min, p.max))
