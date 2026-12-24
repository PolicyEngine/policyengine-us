import numpy as np


def weekly_benefit_amount(high_quarter_wages, second_high_quarter_wages, p):
    """Delaware's weekly benefit amount for the wages of one record's two
    highest quarters.

    p is the parameter node gov.states.de.dol.unemployment_insurance.wba.
    """
    two_quarter_wages = np.maximum(high_quarter_wages + second_high_quarter_wages, 0)
    # 19 Del. C. § 3313(t): drop any fractional dollar, then apply the bounds.
    computed_amount = np.floor(two_quarter_wages / p.divisor)
    return np.clip(computed_amount, p.min_amount, p.max_amount)
