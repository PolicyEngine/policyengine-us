import numpy as np


def weekly_benefit_amount(high_quarter_wages, p):
    """South Dakota's weekly benefit amount for one highest quarter's wages.

    p is the parameter node gov.states.sd.dlr.unemployment_insurance.wba.
    """
    amount = np.floor(high_quarter_wages / p.divisor)
    return np.clip(amount, p.min_amount, p.max_amount)
