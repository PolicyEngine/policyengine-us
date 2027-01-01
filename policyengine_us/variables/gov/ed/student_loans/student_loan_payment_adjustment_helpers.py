from policyengine_us.model_api import *

# A calculated payment is compared with the regulation's dollar thresholds
# before it is rounded to the cent. An amount within a tolerance of a
# threshold counts as equal to it, so float32 error cannot move an exact
# amount across the threshold. Each tolerance is wider than float32 error.
# For the positive, uncapped income-based payment computed before the test,
# at a 100% Direct Loan share, each is also narrower than the step between
# payments on incomes a cent apart.
#
# The $5 test of 685.209(g)(1)(iii): float32 error in a payment near $5 is
# about $0.000001, so an exact $5 such as 15% x $400 / 12 stays $5. For that
# payment at a 100% share, a cent of income moves it by at least
# 5% x $0.01 / 12 = $0.00004 (SAVE's undergraduate rate, the lowest rate of
# the three plans), so $4.99996 on an income ending in .99 stays below $5.
# The payment is multiplied by the Direct Loan share
# (income_driven_repayment_balance_share), so the step shrinks with the
# share: at 10%, a payment of $4.999992 falls within the tolerance.
SMALL_PAYMENT_THRESHOLD_TOLERANCE = 1e-5
# The $0 test of 685.209(g)(2): float32 holds an income below $64,000 to
# within $0.004, so an income equal to the poverty guideline computes to at
# most 20% x $0.004 / 12 = $0.00007 of Income-Contingent Repayment payment. A
# cent of income above the guideline gives 20% x $0.01 / 12 = $0.00017.
INCOME_CONTINGENT_ZERO_TOLERANCE = 1e-4


def small_payment_adjustment(calculated_payment, small_payment):
    """Small payment adjustment of 34 CFR 685.209(g)(1)(iii) for the SAVE,
    Income-Based Repayment and Pay As You Earn plans: a calculated or
    prorated payment less than the threshold ($5) is $0, and one at or above
    it is no less than the minimum ($10). The test uses the unrounded amount,
    and the payment is then rounded to the cent."""
    below_threshold = (
        calculated_payment < small_payment.threshold - SMALL_PAYMENT_THRESHOLD_TOLERANCE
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
    positive = calculated_payment > INCOME_CONTINGENT_ZERO_TOLERANCE
    return where(
        positive,
        max_(np.round(calculated_payment, 2), minimum_payment),
        0,
    )
