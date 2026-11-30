from policyengine_us.model_api import *

# A calculated payment is compared with the regulation's dollar thresholds
# before it is rounded to the cent. An amount within this tolerance (a
# hundredth of a cent) of a threshold counts as equal to it, so float32 error
# cannot move an exact amount across the threshold: an exact $5 such as
# 15% x $400 / 12, or a $0 ICR payment when a computed income equals the
# guideline. float32 holds an income below $64,000 to within $0.004, which
# is at most 20% x $0.004 / 12 = $0.00007 of ICR payment.
PAYMENT_THRESHOLD_TOLERANCE = 1e-4


def small_payment_adjustment(calculated_payment, small_payment):
    """Small payment adjustment of 34 CFR 685.209(g)(1)(iii) for the SAVE,
    Income-Based Repayment and Pay As You Earn plans: a calculated or
    prorated payment less than the threshold ($5) is $0, and one at or above
    it is no less than the minimum ($10). The test uses the unrounded amount,
    and the payment is then rounded to the cent."""
    below_threshold = (
        calculated_payment < small_payment.threshold - PAYMENT_THRESHOLD_TOLERANCE
    )
    return where(
        below_threshold,
        0,
        max_(np.round(calculated_payment, 2), small_payment.minimum),
    )


def income_contingent_minimum_payment_adjustment(calculated_payment, minimum_payment):
    """Minimum payment of 34 CFR 685.209(g)(2) for the Income-Contingent
    Repayment plan: a calculated payment greater than $0 and less than or
    equal to the minimum ($5) is the minimum. The test uses the unrounded
    amount, and the payment is then rounded to the cent."""
    positive = calculated_payment > PAYMENT_THRESHOLD_TOLERANCE
    return where(
        positive,
        max_(np.round(calculated_payment, 2), minimum_payment),
        0,
    )
