"""Check that state unemployment insurance wage inputs describe a real record.

State unemployment insurance (UI) models take a claimant's quarterly wages as
direct inputs: base-period wages B, the highest quarter's wages H and, where a
state's formulas read them, the second-highest quarter's wages S, the highest
two consecutive quarters' wages C and the number of base-period quarters with
wages Q. Some combinations of these inputs cannot come from any real wage
record, such as zero wages in every quarter with positive base-period wages. A
model that reads only some of the inputs can pay a benefit on such a record.
ui_wage_record_fits rejects those records. It checks the necessary
conditions listed below for a record with wages; it is not a statutory
eligibility condition. Inputs are real numbers in dollars, except the count Q.

The base period spans at most n calendar quarters, where n is
max_base_period_quarters, a whole number from 1 to 64: four by default, as
the standard and alternative base periods are. A state whose law extends the base period past four
quarters, as some do for a claimant who could not work for a time, passes the
most quarters the extended period can span. Then only B <= nH and the range
of Q change, and S and C, whose identities below assume four quarters, cannot
be passed with any n other than four. Write the quarters' wages, in calendar order, as q1 to qn, each at
least zero. Every real record with wages then satisfies these identities.
They are necessary conditions only: a record that meets them all need not be
possible.

- H > 0. Positive base-period wages need a positive highest quarter. A record
  with no wages fails too. A state whose law lets a claimant qualify with no
  base-period wages, such as a Minnesota subsequent account, exempts that
  record in its own formula.
- H <= B <= nH, since B adds up to n quarters, none above H. With n = 1,
  B = H (in read cents).
- With S (n = 4): 0 <= S <= H, H + S <= B and B <= H + 3S, since the two
  other quarters are each at most S. S = 0 means wages in one quarter, so
  B = H (in read cents; see below), and with C, C = H.
- With C (n = 4): H <= C, since the highest quarter and a neighbour form a
  consecutive pair; C <= H + S (or C <= 2H without S), since no two quarters
  add to more than the two highest; C <= B; and B <= 2C, since q1 + q2 and
  q3 + q4 are both consecutive pairs.
- With Q, counting the quarters with any wages: Q is a whole number from 0 to
  n, and H + (Q - 1) cents <= B <= Q x H, since each quarter with wages has at
  most H and each besides the highest has at least a cent. Q = 1 means B = H
  (in read cents), and with B >= H > 0, Q = 0 fails.
- With S and Q: S = 0 means Q <= 1, and Q = 1 means S = 0, since S > 0 is a
  second quarter with wages.

Pass S, C or Q when a formula behind the state's eligibility test or benefit
reads it, and leave it out otherwise. A passed input is part of the record,
so its zero is a real zero: with B > H, S = 0 fails, because the formulas
would compute a benefit from a record that cannot exist. An input left out
adds no identity. A wage input that is negative or non-finite once converted
to float32 fails.

Some states' base-period wages leave out wages that their high quarter keeps:
Texas benefit wage credits leave out wages that qualified an earlier claim
(Texas Labor Code section 207.004(b)), while its high quarter keeps them
(section 207.002(a)). For such a claimant, pass
base_period_wages_can_fall_short as True, or as a bool array with one entry per
claimant. B can then be smaller than the base-period total, so the checks
on its lower bounds (H <= B, H + S <= B, C <= B and H + (Q - 1) cents <= B)
do not apply. With S = 0, Q = 1 or n = 1, the check still requires B <= H
in read cents. Q = 1 can coexist with S > 0 when the second-highest quarter
contributes no benefit wage credits. The remaining identities apply whether
Q counts quarters with benefit wage credits, as in Texas, or all quarters
with wages.

PolicyEngine Core stores float inputs as float32. Rounding a stored value to
the nearest cent recovers every whole-cent amount below $131,072 exactly, but
not above it: float32 stores $150,000.23 and $150,000.24 alike. Each amount is
read once as the nearest whole cent of its stored value; above $131,072 that
reading is off by at most e = floor(0.5 + 50 x spacing) cents, where spacing
is the float32 gap at the stored value in dollars: one cent from $131,072, two
from $262,144, three from $524,288 and six from $1,048,576. Reading keeps
order and equality, so an identity between two inputs (H <= B, S <= H,
H <= C, C <= B, B = H, C = H and, where B can fall short, B <= H) is checked exactly
on the read cents. Amounts that
float32 stores alike read alike: with S = 0, Q = 1 or n = 1, B of $150,000.24 and H
of $150,000.23 count as equal.

An identity with a sum or a multiple, L <= R, is checked on the stored amounts,
because reading each one as whole cents can break it. When a later year has no
wages of its own, PolicyEngine Core multiplies the last ones entered by the
growth in incomes since, in one step and by the same factor for each, and stores
the results, which have fractions of a cent. Four quarters of $5,000.13 and their total of $20,000.52 grow by 3%
to $5,150.1339 and $20,600.5356. To the nearest cent that is $20,600.54, two
cents more than four times $5,150.13. So L <= R passes when L - R is at most the
sum over its inputs of |coefficient| x 3 x 50 x spacing cents. One rounding moves
an amount by up to 50 x spacing cents, and there can be three of that size: one
for storing the result, and two for storing the amount entered, whose error grows
with it. In the lower bound with Q, a cent can have shrunk with incomes, so if an
amount is not in whole cents each quarter besides the highest counts as half a
cent.

So every real record passes, as entered or grown, unless incomes fell and some of
its quarters held only a cent or a few. That holds for amounts under $2 trillion.
They reach float32 through float64, whose own rounding can add a cent far above
that. In exchange, a record that is off by a little can pass too, and more so the
larger the wages: by a cent for some records from a total of about $28,670; by six
cents for four quarters of $41,666.67; and by 43 cents for four of $500,000. Equal
quarters can be off by a little at any size, as the next paragraph says.

One exception lets claimants divide B evenly and round each paid quarter
to the same cent amount H. This checks entries only. No state requires an
even split. For q = Q if supplied, or any q from 2 through n otherwise, B
can miss qH by at most floor(q/2) cents. S must equal H. C can be twice H
or the rounded share 2B/q (so qC can miss 2B by at most floor(q/2) cents).
It is H if the wages came in two quarters that aren't neighbors.
Either direction of a half-cent tie works. Only inputs at $131,072 or more
need an allowance for lost whole cents in these sums.

A fraction of a cent signals growth. Compare stored amounts then, doubling
the cent allowances and allowing the three storage roundings above. This
covers growth up to a doubling and is wider than needed for smaller increases.
The model's per-capita adjusted gross income index first doubles from 2026
after 21 years (1.957 times in 2046, 2.029 in 2047). A grown record that
happens to land on whole cents can still be refused.

The module also has two
helpers for a state's own benefit formulas, whole_cents and reaches_multiple. They use
float64 and allow for no reading error: each amount counts as its nearest whole
cent, and the comparison is exact on those cents. Their docstrings say what that
means above $131,072 and for amounts with a fraction of a cent.
"""

import numpy as np

# The most storage roundings, of the size of the amount now stored, in an amount that
# grew: one for the result and two for the amount entered. The most that rounding can
# move an amount is between a 2**-25 and a 2**-24 share of it. So the entered amount's
# error, grown, is less than twice the result's.
_ROUNDINGS = 3
_to_int = np.frompyfunc(int, 1, 1)
# The float32 gap at its largest finite value, which np.spacing reports as
# infinite because the next value up is infinity.
_TOP_SPACING = 2.0**104
# The longest base period the check accepts, in quarters. Any count up to it
# compares exactly with a float64 quarter count.
_MOST_QUARTERS = 64


def _as_ints(values):
    return np.asarray(_to_int(values), dtype=object)


def nearest_cents(amount):
    """Read stored float32 dollar amounts once, as whole cents.

    Returns Python integers. A non-finite amount reads as zero cents; _read
    flags it invalid. For H the check H >= 1 cent rejects it, and for B the
    validity flag does.
    """
    with np.errstate(all="ignore"):
        stored = np.asarray(amount, dtype=np.float32)
        finite = np.where(np.isfinite(stored), stored, np.float32(0))
        return _as_ints(np.round(finite.astype(np.float64) * 100))


def reading_error_cents(amount):
    """Most whole cents that nearest_cents can be off for a whole-cent amount.

    np.spacing underflows at zero and overflows at the largest float32, so
    its warnings are off here; the largest value takes _TOP_SPACING.
    """
    with np.errstate(all="ignore"):
        stored = np.asarray(amount, dtype=np.float32)
        finite = np.where(np.isfinite(stored), np.abs(stored), np.float32(0))
        spacing = np.spacing(finite).astype(np.float64)
        spacing = np.where(np.isfinite(spacing), spacing, _TOP_SPACING)
        return _as_ints(np.floor(0.5 + 50 * spacing))


def _read(amount):
    """(cents, whether the amount is finite and >= 0).

    A non-finite amount reads as zero cents with the flag False. NumPy
    floating-point warnings are off here: a non-finite amount, a signalling
    NaN included, is handled by the validity flag.
    """
    with np.errstate(all="ignore"):
        stored = np.asarray(amount, dtype=np.float32)
        finite = np.isfinite(stored)
        valid = finite & (np.where(finite, stored, np.float32(0)) >= 0)
        return nearest_cents(stored), valid


def _stored_cents(amount):
    """(stored cents, most cents storage can move them, whether a fraction).

    The last says that no whole number of cents is stored as this amount.
    """
    with np.errstate(all="ignore"):
        stored = np.asarray(amount, dtype=np.float32)
        finite = np.where(np.isfinite(stored), stored, np.float32(0))
        cents = finite.astype(np.float64) * 100
        rounding = 50 * np.minimum(np.spacing(np.abs(finite)), _TOP_SPACING).astype(
            np.float64
        )
        return cents, rounding, np.abs(cents - np.round(cents)) > rounding


def whole_cents(amount):
    """Read stored float32 dollar amounts as float64 whole cents.

    For comparing wages, and before taking a percentage and dropping the cents: in
    single precision, 4.25% of $6,376.47 comes out as $271, not $270.999975.

    Exact for every whole-cent amount below $131,072. Above that, float32 has
    already lost the cents, so the reading can be off by up to the number that
    reading_error_cents gives: $131,072.10 reads as $131,072.09. An amount with a
    fraction of a cent, which the model makes when it carries wages to a later year
    with income growth, counts as its nearest cent.
    """
    return np.round(np.asarray(amount, dtype=np.float64) * 100)


def reaches_multiple(wage_cents, multiple, other_wage_cents):
    """Whether wages are at least a multiple of other wages, both in whole cents.

    Comparing float32 dollars instead can refuse wages exactly at the line: at
    1.25 times $1,024.68, $1,280.85 is stored just below it and the product just
    above. A required amount with a fraction of a cent is not rounded down. The
    rounding to a millionth of a cent only removes float64 noise, as from 1.4 or
    0.4, which binary floats cannot hold.

    The answer is right for whole-cent wages below $131,072. When a total is above
    that, a claimant near the line can land on either side of it, because float32 no
    longer holds the cents. How near depends on the size of the wages: up to the
    total's reading_error_cents plus the multiple times the other wages'. That is a
    cent or two just above $131,072 and about 20 cents at $2 million. Wages with a
    fraction of a cent count as their nearest cent, so a claimant within about a
    cent of the line can also land on either side. Comparing dollars has the same
    limits, but does not always give the same answer there.

    An infinite total reaches any finite requirement, so a formula that uses this
    must refuse infinite wages itself.
    """
    # In single precision the product and its rounding could go above the line.
    other_wage_cents = np.asarray(other_wage_cents, dtype=np.float64)
    return wage_cents >= np.round(multiple * other_wage_cents, 6)


def _sum_test(amounts):
    """A test of whether a sum of coefficient x amount is at most zero.

    It allows for how far rounding can have moved each stored amount. amounts maps
    names to dollars. The test can add a cent for each quarter besides the highest.
    """
    stored = {k: _stored_cents(v) for k, v in amounts.items()}
    grown = False
    for _, _, has_fraction in stored.values():
        grown = grown | has_fraction

    def at_most_zero(extra_quarters=0, **coefficients):
        # A cent that shrank with incomes counts as half a cent. Only an amount that
        # is not in whole cents shows that the record grew.
        exact = np.where(grown, np.multiply(extra_quarters, 0.5), extra_quarters)
        rounding = 0.0
        for name, k in coefficients.items():
            weight = np.asarray(k, dtype=np.float64)
            exact = exact + weight * stored[name][0]
            rounding = rounding + np.abs(weight) * stored[name][1]
        return exact <= _ROUNDINGS * rounding

    return at_most_zero


def evenly_divided_wages(
    base_period_wages,
    high_quarter_wages,
    second_high_quarter_wages=None,
    highest_two_consecutive_quarter_wages=None,
    quarters_with_wages=None,
    max_base_period_quarters=4,
):
    """Can equal shares of the total give the entered rounded quarters?"""
    amounts = {"b": base_period_wages, "h": high_quarter_wages}
    if second_high_quarter_wages is not None:
        amounts["s"] = second_high_quarter_wages
    if highest_two_consecutive_quarter_wages is not None:
        amounts["c"] = highest_two_consecutive_quarter_wages

    cents = {}
    errors = {}
    stored = {}
    valid = True
    grown = False
    for name, amount in amounts.items():
        cents[name], ok = _read(amount)
        valid = valid & ok
        errors[name] = reading_error_cents(amount)
        stored[name] = _stored_cents(amount)
        grown = grown | stored[name][2]
    valid = valid & (cents["h"] >= 1)
    if "s" in amounts:
        valid = valid & (cents["s"] == cents["h"])

    def matches(left, a, right, b, allowance):
        # Compare a * left and b * right in cents, weighting each input's
        # error by the number of times it appears in the comparison.
        x, dx, _ = stored[left]
        y, dy, _ = stored[right]
        return np.where(
            grown,
            np.abs(a * x - b * y) <= 2 * allowance + _ROUNDINGS * (a * dx + b * dy),
            np.abs(a * cents[left] - b * cents[right])
            <= allowance + a * errors[left] + b * errors[right],
        )

    fits = False
    for q in range(2, max_base_period_quarters + 1):
        candidate = matches("b", 1, "h", q, q // 2)
        if quarters_with_wages is not None:
            with np.errstate(invalid="ignore"):
                candidate = candidate & (np.asarray(quarters_with_wages) == q)
        if "c" in amounts:
            candidate = candidate & (
                matches("c", 1, "h", 2, 0)
                | matches("c", q, "b", 2, q // 2)
                # Two paid quarters that aren't neighbors.
                | ((q == 2) & matches("c", 1, "h", 1, 0))
            )
        fits = fits | candidate
    return valid & fits


def ui_wage_record_fits(
    base_period_wages,
    high_quarter_wages,
    second_high_quarter_wages=None,
    highest_two_consecutive_quarter_wages=None,
    quarters_with_wages=None,
    max_base_period_quarters=4,
    base_period_wages_can_fall_short=False,
):
    """False where each person's wage inputs cannot come from a real base
    period with wages, under the identities in the module docstring, and are
    not an even split of one that was rounded to cents. True does not prove
    that they can.

    Pass base-period and high-quarter wages, and the second-highest quarter's
    wages, the highest two consecutive quarters' wages and the number of
    base-period quarters with any wages where a formula behind the state's
    eligibility test or benefit reads them. Leave the others out. Pass
    max_base_period_quarters only where the state's law can extend the base
    period past four quarters, and base_period_wages_can_fall_short only
    where the state's base-period wages can leave out wages its high quarter
    keeps. Returns a bool array.
    """
    n = max_base_period_quarters
    if isinstance(n, (bool, np.bool_, np.timedelta64)) or not isinstance(
        n, (int, np.integer)
    ):
        raise TypeError("max_base_period_quarters must be an integer scalar")
    n = int(n)
    if not 1 <= n <= _MOST_QUARTERS:
        raise ValueError(f"max_base_period_quarters must be from 1 to {_MOST_QUARTERS}")
    if n != 4 and (
        second_high_quarter_wages is not None
        or highest_two_consecutive_quarter_wages is not None
    ):
        raise ValueError(
            "The second-quarter and consecutive-quarter identities assume a "
            "four-quarter base period"
        )
    # True where B can fall short of the base-period total; there the
    # identities that bound B from below are dropped.
    short = np.asarray(base_period_wages_can_fall_short, dtype=bool)
    # A non-finite or negative H reads as at most zero cents, so H >= 1 cent
    # rejects it. B takes its validity flag, since a B that can fall short
    # has no lower bound to reject it.
    b, b_valid = _read(base_period_wages)
    h, _ = _read(high_quarter_wages)
    amounts = {"b": base_period_wages, "h": high_quarter_wages}
    if second_high_quarter_wages is not None:
        amounts["s"] = second_high_quarter_wages
    if highest_two_consecutive_quarter_wages is not None:
        amounts["c"] = highest_two_consecutive_quarter_wages
    at_most_zero = _sum_test(amounts)
    fits = b_valid & (h >= 1) & (short | (h <= b)) & at_most_zero(b=1, h=-n)
    if n == 1:
        # One quarter holds every wage, so B <= H exactly on the read cents,
        # as for S = 0 or Q = 1; with H <= B, that makes B = H.
        fits = fits & (b <= h)

    if second_high_quarter_wages is not None:
        s, s_valid = _read(second_high_quarter_wages)
        fits = (
            fits
            & s_valid
            & (s <= h)
            & (short | at_most_zero(h=1, s=1, b=-1))
            & at_most_zero(b=1, h=-1, s=-3)
            & ((s != 0) | (b <= h))
        )

    if highest_two_consecutive_quarter_wages is not None:
        c, c_valid = _read(highest_two_consecutive_quarter_wages)
        # C <= H + S, or C <= 2H without S.
        top_two = {"h": -2} if second_high_quarter_wages is None else {"h": -1, "s": -1}
        fits = (
            fits
            & c_valid
            & (h <= c)
            & at_most_zero(c=1, **top_two)
            & (short | (c <= b))
            & at_most_zero(b=1, c=-2)
        )
        if second_high_quarter_wages is not None:
            # Wages in one quarter make that quarter the highest pair, so
            # C = H exactly; C <= B <= H implies it unless B can fall short.
            fits = fits & ((s != 0) | (c <= h))

    if quarters_with_wages is not None:
        with np.errstate(all="ignore"):
            count = np.asarray(quarters_with_wages, dtype=np.float64)
            finite = np.where(np.isfinite(count), count, -1.0)
            whole = (finite == np.round(finite)) & (finite >= 0) & (finite <= n)
        q = _as_ints(np.where(whole, finite, 0.0))
        fits = (
            fits
            & whole
            & at_most_zero(b=1, h=-q)
            & ((q != 1) | (b <= h))
            & (short | at_most_zero(q - 1, h=1, b=-1))
        )
        if second_high_quarter_wages is not None:
            # S > 0 is a second quarter with wages. A count of quarters that
            # hold B's wages can leave it out, so Q = 1 with S > 0 fits there.
            fits = fits & ((s != 0) | (q <= 1)) & (short | (q != 1) | (s == 0))

    if not np.all(fits):
        fits = fits | evenly_divided_wages(
            base_period_wages,
            high_quarter_wages,
            second_high_quarter_wages,
            highest_two_consecutive_quarter_wages,
            quarters_with_wages,
            n,
        )
    return np.asarray(fits, dtype=bool)


def reaches_multiple_as_stored(wages, multiple, other_wages):
    """Whether wages are at least a multiple of other wages, both in dollars.

    For inputs in double precision. When wages carry into a later year, all of them
    grow by the same factor, so growth doesn't change the answer. Rounding each grown
    amount to its nearest cent first could. The allowance of a hundred-thousandth of a
    cent only covers float64 noise.
    """
    wage_cents = np.asarray(wages, dtype=np.float64) * 100
    other_wage_cents = np.asarray(other_wages, dtype=np.float64) * 100
    return wage_cents - multiple * other_wage_cents >= -1e-5
