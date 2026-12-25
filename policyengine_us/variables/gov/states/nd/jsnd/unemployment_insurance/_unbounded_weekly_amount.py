import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


def nd_ui_unbounded_weekly_amount(
    high_quarter, second_high_quarter, third_high_quarter, divisor
):
    """1/65 of the two highest quarters and half the third, in whole dollars."""
    # Work in whole cents before dividing and rounding down.
    two_and_half_quarters_cents = (
        whole_cents(high_quarter)
        + whole_cents(second_high_quarter)
        + whole_cents(third_high_quarter) / 2
    )
    return np.floor(two_and_half_quarters_cents / (divisor * 100))


def nd_ui_bounded_weekly_amount(
    high_quarter, second_high_quarter, third_high_quarter, p
):
    """The unbounded amount, held to the minimum and maximum.

    p is the parameter node gov.states.nd.jsnd.unemployment_insurance.wba.
    """
    amount = nd_ui_unbounded_weekly_amount(
        high_quarter, second_high_quarter, third_high_quarter, p.divisor
    )
    return np.minimum(np.maximum(amount, p.min_amount), p.max_amount)
