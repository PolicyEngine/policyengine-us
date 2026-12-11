"""Check that state unemployment insurance wage inputs describe a real record.

State unemployment insurance (UI) models take a claimant's quarterly wages as
direct inputs: base-period wages B, the highest quarter's wages H and, where a
state's formulas need them, the second-highest quarter's wages S, the highest
two consecutive quarters' wages C and the number of base-period quarters with
wages Q. Some combinations of these inputs cannot come from any real wage
record, such as zero wages in every quarter with positive base-period wages. A
model that reads only some of the inputs can pay a benefit on such a record.
ui_wage_record_fits rejects those records. It tests whether the inputs are
consistent with each other; it is not a statutory eligibility condition.

A base period is four consecutive calendar quarters, whether it is the
standard, an alternative or an extended base period. Write its quarters'
wages, in calendar order, as q1, q2, q3 and q4, each at least zero. Every real
record then satisfies these identities, which are necessary conditions only:

- H > 0. Positive base-period wages need a positive highest quarter, and a
  claimant with no base-period wages qualifies in no state.
- H <= B <= 4H, since B adds four quarters, none above H.
- With S: 0 <= S <= H, H + S <= B and B <= H + 3S, since the two other
  quarters are each at most S.
- With C: H <= C, since the highest quarter and a neighbour form a
  consecutive pair; C <= H + S (or C <= 2H without S), since no two quarters
  add to more than the two highest; C <= B; and B <= 2C, since q1 + q2 and
  q3 + q4 are both consecutive pairs.
- With Q, counting the quarters with any wages: Q <= 4 and B <= Q x H, since
  each quarter with wages has at most H. With B >= H > 0, this makes Q >= 1.

S, C and Q default to zero. A zero for any of them is read as not supplied,
so it adds no identity, and a caller who supplies only B and H gets the same
result whatever other people in the simulation supply. A negative S, C or Q
always fails.

PolicyEngine Core stores float inputs as float32, which represents every
whole cent below $131,072 but not above it: it stores $150,000.23 and
$150,000.24 alike. Each amount is read once as the nearest whole cent of its
stored value. Reading a whole-cent amount that way is exact below $131,072,
and above it is off by at most e = floor(0.5 + 50 x spacing) cents, where
spacing is the float32 gap at the stored value in dollars: one cent from
$131,072, two from $262,144, three from $524,288 and six from $1,048,576. An
identity L <= R passes when, in read cents, L - R is at most the sum over its
inputs of |coefficient| x e. Below $131,072 every identity is therefore
exact, and above it no real whole-cent record is rejected.
"""

import numpy as np


def nearest_cents(amount):
    """Read stored float32 dollar amounts once, as exact whole cents."""
    stored = np.asarray(amount, dtype=np.float32).astype(np.float64)
    return np.round(stored * 100).astype(object)


def reading_error_cents(amount):
    """Most whole cents that nearest_cents can be off for a whole-cent amount."""
    spacing = np.spacing(np.abs(np.asarray(amount, dtype=np.float32)))
    return np.floor(0.5 + 50 * spacing.astype(np.float64)).astype(np.int64)


def _whole(count):
    return np.asarray(count).astype(np.int64).astype(object)


def ui_wage_record_fits(
    base_period_wages,
    high_quarter_wages,
    second_high_quarter_wages=None,
    highest_two_consecutive_quarter_wages=None,
    quarters_with_wages=None,
):
    """Whether each person's wage inputs could come from a real base period.

    Pass base-period and high-quarter wages, and any of the second-highest
    quarter's wages, the highest two consecutive quarters' wages and the
    number of base-period quarters with any wages that the state's model has.
    Leave out an input the model does not have. Returns a bool array.
    """
    b = nearest_cents(base_period_wages)
    h = nearest_cents(high_quarter_wages)
    b_error = reading_error_cents(base_period_wages)
    h_error = reading_error_cents(high_quarter_wages)

    fits = (
        (h >= 1) & (h - b <= h_error + b_error) & (b - 4 * h <= b_error + 4 * h_error)
    )

    if second_high_quarter_wages is None:
        s = 0 * h
        s_error = 0 * h_error
    else:
        s = nearest_cents(second_high_quarter_wages)
        s_error = reading_error_cents(second_high_quarter_wages)
    has_s = s > 0
    with_s = (
        (s - h <= s_error + h_error)
        & (h + s - b <= h_error + s_error + b_error)
        & (b - h - 3 * s <= b_error + h_error + 3 * s_error)
    )
    fits = fits & (s >= 0) & (~has_s | with_s)

    if highest_two_consecutive_quarter_wages is not None:
        c = nearest_cents(highest_two_consecutive_quarter_wages)
        c_error = reading_error_cents(highest_two_consecutive_quarter_wages)
        # C <= H + S when S is supplied, and C <= 2H otherwise.
        top_two = np.where(has_s, h + s, 2 * h)
        top_two_error = np.where(has_s, h_error + s_error, 2 * h_error)
        with_c = (
            (h - c <= h_error + c_error)
            & (c - top_two <= c_error + top_two_error)
            & (c - b <= c_error + b_error)
            & (b - 2 * c <= b_error + 2 * c_error)
        )
        fits = fits & (c >= 0) & ((c == 0) | with_c)

    if quarters_with_wages is not None:
        q = _whole(quarters_with_wages)
        with_q = (q <= 4) & (b - q * h <= b_error + q * h_error)
        fits = fits & (q >= 0) & ((q == 0) | with_q)

    return np.asarray(fits, dtype=bool)
