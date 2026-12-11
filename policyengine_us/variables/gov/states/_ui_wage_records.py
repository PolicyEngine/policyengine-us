"""Check that state unemployment insurance wage inputs describe a real record.

State unemployment insurance (UI) models take a claimant's quarterly wages as
direct inputs: base-period wages B, the highest quarter's wages H and, where a
state's formulas read them, the second-highest quarter's wages S, the highest
two consecutive quarters' wages C and the number of base-period quarters with
wages Q. Some combinations of these inputs cannot come from any real wage
record, such as zero wages in every quarter with positive base-period wages. A
model that reads only some of the inputs can pay a benefit on such a record.
ui_wage_record_fits rejects those records. It tests whether the inputs are
consistent with each other; it is not a statutory eligibility condition.

The check assumes a base period of four calendar quarters, as the standard
and alternative base periods are. A base period extended beyond four quarters,
which some states allow a claimant who could not work for a time, is not
modeled, and its wages can exceed 4H. Write the four quarters' wages, in
calendar order, as q1, q2, q3 and q4, each at least zero. Every real record
then satisfies these identities, which are necessary conditions only:

- H > 0. Positive base-period wages need a positive highest quarter, and a
  claimant with no base-period wages qualifies in no state.
- H <= B <= 4H, since B adds four quarters, none above H.
- With S: 0 <= S <= H, H + S <= B and B <= H + 3S, since the two other
  quarters are each at most S. So S = 0 means wages in one quarter, and B = H.
- With C: H <= C, since the highest quarter and a neighbour form a
  consecutive pair; C <= H + S (or C <= 2H without S), since no two quarters
  add to more than the two highest; C <= B; and B <= 2C, since q1 + q2 and
  q3 + q4 are both consecutive pairs.
- With Q, counting the quarters with any wages: Q is a whole number from 0 to
  4, and B <= Q x H, since each quarter with wages has at most H. With
  B >= H > 0, this makes Q >= 1.

Pass S, C or Q when a formula behind the state's eligibility test or benefit
reads it, and leave it out otherwise. A passed input is part of the record,
so its zero is a real zero: with B > H, S = 0 fails, because the formulas
would compute a benefit from a record that cannot exist. An input left out
adds no identity. A negative or non-finite input fails.

PolicyEngine Core stores float inputs as float32, which represents every
whole cent below $131,072 but not above it: it stores $150,000.23 and
$150,000.24 alike. Each amount is read once as the nearest whole cent of its
stored value. Reading a whole-cent amount that way is exact below $131,072,
and above it is off by at most e = floor(0.5 + 50 x spacing) cents, where
spacing is the float32 gap at the stored value in dollars: one cent from
$131,072, two from $262,144, three from $524,288 and six from $1,048,576. An
identity L <= R passes when, in read cents, L - R is at most the sum over its
inputs of |coefficient| x e. Below $131,072 every identity is therefore
exact, and above it no real whole-cent record is rejected. The bound holds
for amounts under $1 trillion, which reach float32 through float64; above
that, float64's own rounding can add a cent. The arithmetic uses Python
integers, so it cannot overflow.
"""

import numpy as np

_to_int = np.frompyfunc(int, 1, 1)
# The float32 gap at its largest finite value, which np.spacing reports as
# infinite because the next value up is infinity.
_TOP_SPACING = 2.0**104


def _as_ints(values):
    return np.asarray(_to_int(values), dtype=object)


def nearest_cents(amount):
    """Read stored float32 dollar amounts once, as whole cents.

    Returns Python integers. A non-finite amount reads as zero, and
    ui_wage_record_fits rejects it separately.
    """
    stored = np.asarray(amount, dtype=np.float32).astype(np.float64)
    finite = np.where(np.isfinite(stored), stored, 0.0)
    return _as_ints(np.round(finite * 100))


def reading_error_cents(amount):
    """Most whole cents that nearest_cents can be off for a whole-cent amount."""
    stored = np.abs(np.asarray(amount, dtype=np.float32))
    with np.errstate(all="ignore"):
        spacing = np.spacing(stored).astype(np.float64)
    spacing = np.where(np.isfinite(spacing), spacing, _TOP_SPACING)
    return _as_ints(np.floor(0.5 + 50 * spacing))


def _read(amount):
    """(cents, reading error in cents, whether the amount is finite and >= 0)."""
    stored = np.asarray(amount, dtype=np.float32)
    valid = np.isfinite(stored) & (np.where(np.isnan(stored), 0, stored) >= 0)
    return nearest_cents(stored), reading_error_cents(stored), valid


def ui_wage_record_fits(
    base_period_wages,
    high_quarter_wages,
    second_high_quarter_wages=None,
    highest_two_consecutive_quarter_wages=None,
    quarters_with_wages=None,
):
    """Whether each person's wage inputs could come from a real base period.

    Pass base-period and high-quarter wages, and the second-highest quarter's
    wages, the highest two consecutive quarters' wages and the number of
    base-period quarters with any wages where a formula behind the state's
    eligibility test or benefit reads them. Leave the others out. Returns a
    bool array.
    """
    b, b_error, b_valid = _read(base_period_wages)
    h, h_error, h_valid = _read(high_quarter_wages)
    fits = (
        b_valid
        & h_valid
        & (h >= 1)
        & (h - b <= h_error + b_error)
        & (b - 4 * h <= b_error + 4 * h_error)
    )
    # The two highest quarters, for C <= H + S, or C <= 2H without S.
    top_two, top_two_error = 2 * h, 2 * h_error

    if second_high_quarter_wages is not None:
        s, s_error, s_valid = _read(second_high_quarter_wages)
        fits = (
            fits
            & s_valid
            & (s - h <= s_error + h_error)
            & (h + s - b <= h_error + s_error + b_error)
            & (b - h - 3 * s <= b_error + h_error + 3 * s_error)
        )
        top_two, top_two_error = h + s, h_error + s_error

    if highest_two_consecutive_quarter_wages is not None:
        c, c_error, c_valid = _read(highest_two_consecutive_quarter_wages)
        fits = (
            fits
            & c_valid
            & (h - c <= h_error + c_error)
            & (c - top_two <= c_error + top_two_error)
            & (c - b <= c_error + b_error)
            & (b - 2 * c <= b_error + 2 * c_error)
        )

    if quarters_with_wages is not None:
        count = np.asarray(quarters_with_wages, dtype=np.float64)
        finite = np.where(np.isfinite(count), count, -1.0)
        whole = (finite == np.round(finite)) & (finite >= 0) & (finite <= 4)
        q = _as_ints(np.where(whole, finite, 0.0))
        fits = fits & whole & (b - q * h <= b_error + q * h_error)

    return np.asarray(fits, dtype=bool)
