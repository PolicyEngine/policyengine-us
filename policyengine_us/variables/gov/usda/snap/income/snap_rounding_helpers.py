from fractions import Fraction
from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    HALF_A_CENT,
)

# Values of gov.usda.snap.income.rounding.method.
KEEP_CENTS = 0
ROUND_HALF_UP = 1
DROP_CENTS = 2
ROUND_TO_CENTS = 3
# As DROP_CENTS, but an amount less than half a cent under a dollar counts as that
# dollar. It stands for DROP_CENTS in the states not in drop_yearly_cents_states.yaml.
DROP_STORED_CENTS = 4

# How far a calculation's result can be from the true amount, in steps between
# neighboring 32-bit numbers. A step is $0.00003 at $410 and $0.0005 at $4,100.
MAX_STORAGE_STEPS = 4

# A counted share is a whole number of parts. Income divides among the members, and
# costs among the members and then again, so 20 people make at most this many parts.
MOST_PARTS = 400

# A yearly amount can be this many cents under 12 times a whole number of dollars and
# still be less than half a cent a month under it.
CENTS_A_YEAR = range(1, 6)

# Up to this many dollars a year, a step is less than half a cent of the year.
HALF_CENT_STEPS_A_YEAR = 65_536


class SnapRounding(NamedTuple):
    """The method each household's state uses at each step of its SNAP budget.

    7 CFR 273.10(e)(1)(ii) lets a state round each calculation to whole dollars
    or use its cash assistance procedure, which can keep the cents. The
    parameters in gov.usda.snap.income.rounding cite each state's rule.
    """

    # Each person's income from each source, before it is added up.
    each_income: np.ndarray
    # Totals, deductions and any step not listed here.
    amount: np.ndarray
    # The 80 percent of earned income left after the deduction.
    remaining_earnings: np.ndarray
    # Total medical costs, before the disregard is subtracted.
    medical_costs: np.ndarray
    # Total medical costs when they are compared with the disregard.
    medical_test: np.ndarray
    # Total shelter costs, before half of income is subtracted.
    shelter_costs: np.ndarray
    # Half of income in the shelter step.
    half_of_income: np.ndarray
    # The flat deduction for homeless households.
    homeless_shelter: np.ndarray
    # Net income, before 30 percent of it is taken.
    net_income: np.ndarray


def snap_rounding(spm_unit, period, parameters):
    """The rounding methods of each household's state."""
    p = parameters(period).gov.usda.snap.income.rounding
    # Look each state up once, not once for every household that lives there.
    state, place = np.unique(
        spm_unit.household("state_code_str", period), return_inverse=True
    )
    method = p.method[state]
    unlisted = where(method == ROUND_TO_CENTS, ROUND_TO_CENTS, KEEP_CENTS)

    def if_listed(states, step_method, otherwise=unlisted):
        return where(np.isin(state, states), step_method, otherwise)

    medical_costs = if_listed(
        p.medical_costs.round_half_up_states, ROUND_HALF_UP, method
    )
    steps = SnapRounding(
        each_income=if_listed(p.each_income_states, method),
        amount=method,
        remaining_earnings=if_listed(p.remaining_earnings_states, method),
        medical_costs=medical_costs,
        medical_test=if_listed(
            p.medical_costs.unrounded_test_states, KEEP_CENTS, medical_costs
        ),
        shelter_costs=if_listed(
            p.shelter_costs.round_half_up_states,
            ROUND_HALF_UP,
            if_listed(p.shelter_costs.drop_cents_states, DROP_CENTS),
        ),
        half_of_income=if_listed(p.half_of_income_states, method),
        homeless_shelter=if_listed(
            p.homeless_shelter.round_half_up_states,
            ROUND_HALF_UP,
            if_listed(p.homeless_shelter.drop_cents_states, DROP_CENTS, method),
        ),
        # A state that keeps cents until net income rounds it to the nearest dollar,
        # 50 cents up.
        net_income=where(method == KEEP_CENTS, ROUND_HALF_UP, method),
    )
    drops_all_cents = np.isin(state, p.drop_yearly_cents_states)
    return SnapRounding(
        *[
            where((step == DROP_CENTS) & ~drops_all_cents, DROP_STORED_CENTS, step)[
                place
            ]
            for step in steps
        ]
    )


def keep_cents(rounding):
    """The same households with every cent kept, to find their actual income.

    The state's own test still decides who gets a standard medical deduction.
    """
    with_cents = SnapRounding(*[np.full_like(step, KEEP_CENTS) for step in rounding])
    return with_cents._replace(medical_test=rounding.medical_test)


def rounds_any_step(rounding):
    """Whether each household's state rounds any amount before net income."""
    earlier = rounding._asdict()
    earlier.pop("net_income")
    return np.any([step != KEEP_CENTS for step in earlier.values()], axis=0)


def round_half_up(amount):
    """Round to whole dollars: 1-49 cents down and 50-99 cents up.

    The rules count whole cents, so the amount is rounded to cents first. That
    also absorbs single-precision error on an exact 50 cents (1,305.50 stored
    as 1,305.4999). A loss rounds by its size.
    """
    cents = np.round(amount, 2)
    return np.sign(cents) * np.floor(np.abs(cents) + 0.5)


def round_to_cents(amount):
    """Round to the nearest cent, half a cent up: 1,709.0833 is 1,709.08.

    A twelfth of a yearly amount ends in twelfths of a cent. Rounding to a tenth of a
    cent first finds the half that storage in 32 bits moved a little. A share of an
    amount can end closer to half a cent than that, so counted_part has rounded it.
    """
    cents = np.asarray(amount, dtype=np.float64) * 100
    return np.sign(cents) * np.floor(np.round(np.abs(cents), 1) + 0.5) / 100


def entered_amount(amount):
    """A stored monthly amount in 64 bits, as the whole cents that were entered.

    An entry in whole cents is for a month or a year, and a twelfth of a year is stored
    in 32 bits again. So the entry is the whole cents that are stored as exactly this
    amount. Where none are, as after a percentage, the amount stays as stored. That can
    happen to an entry above $65,536 a year too, and it can then be a cent off.
    """
    stored = np.asarray(amount, dtype=np.float32)
    exact = stored.astype(np.float64)
    month = np.round(exact, 2)
    year = np.round(exact * MONTHS_IN_YEAR, 2)
    return select(
        [
            month.astype(np.float32) == stored,
            year.astype(np.float32) / MONTHS_IN_YEAR == stored,
        ],
        [month, year / MONTHS_IN_YEAR],
        default=exact,
    )


def exact_share(share):
    """A stored share in 64 bits, as the fraction it stands for: 4/5, not 0.800000012.

    A share that was entered as another number stays as entered.
    """
    stored, places = np.unique(np.asarray(share, dtype=np.float32), return_inverse=True)
    fractions = np.array(
        [float(Fraction(float(x)).limit_denominator(MOST_PARTS)) for x in stored]
    )
    is_fraction = np.abs(stored - fractions) <= MAX_STORAGE_STEPS * np.spacing(stored)
    return where(is_fraction, fractions, stored)[places]


def counted_part(amount, share, method):
    """The part of a monthly amount that counts, at each member's counted `share`.

    Where amounts round to cents, a part of an amount rounds here, once: 4/5 of
    18,000.52 / 12 is 1,200.034667, so 1,200.03. It can end closer to half a cent than
    32 bits can tell, so it is worked out in 64 bits from the amount that was entered.
    An amount that counts whole, and every amount in the other states, only multiplies.
    """
    part = amount * share
    is_rounded = (method == ROUND_TO_CENTS) & (share != 1) & (part != 0)
    if not np.any(is_rounded):
        return part
    exact = entered_amount(amount[is_rounded]) * exact_share(share[is_rounded])
    # Six decimals of a cent leave out the error of 64 bits.
    cents = np.floor(np.round(np.abs(exact) * 100, 6) + 0.5)
    rounded = np.zeros_like(part)
    rounded[is_rounded] = np.sign(exact) * cents / 100
    return where(is_rounded, rounded, part)


def drop_cents(amount, is_yearly=None):
    """Drop the cents of an amount, toward zero.

    A share of a whole-cent amount can end just under a dollar, and its cents
    drop too: 1,229.99 shared by three is 409.996667, so 409. An amount within
    four storage steps of the next dollar counts as that dollar, so that 410
    stored as 409.99997 stays 410. Above $16,384 four steps are more than half a
    cent, so the error stops there: 99,999.99 stays 99,999.

    A yearly amount can be that close too. 24,587.99 / 12 is 2,048.99917, so 2,048.
    It is always stored as the same number, which tells it apart from 2,049 stored a
    little low. Above $65,536 a year, a total of several amounts or a share of one can
    be stored as that number too. So `is_yearly` says which amounts are one whole
    yearly amount. The others aren't checked: a third of 18,467.99 / 12 is 512.99972
    and counts as 513. Without `is_yearly`, amounts up to that size are checked.
    """
    size = np.abs(np.asarray(amount, dtype=np.float64))
    stored = size.astype(np.float32)
    steps = MAX_STORAGE_STEPS * np.spacing(stored)
    dollars = np.floor(size + min_(steps, HALF_A_CENT))
    if is_yearly is None:
        is_yearly = size < HALF_CENT_STEPS_A_YEAR / MONTHS_IN_YEAR
    year = dollars * MONTHS_IN_YEAR
    is_cents_under = np.any(
        [
            stored == (year - cents / 100).astype(np.float32) / MONTHS_IN_YEAR
            for cents in CENTS_A_YEAR
        ],
        axis=0,
    )
    is_cents_under = is_yearly & (stored < dollars) & is_cents_under
    return np.sign(amount) * (dollars - is_cents_under)


def round_snap_amount(amount, method, is_yearly=None):
    """Round a monthly SNAP amount by each household's `method`.

    `is_yearly` says which amounts are one whole yearly amount: see drop_cents.

    Most amounts are zero, and no method changes a zero. So each method only looks
    at the other amounts of its own households. The result is in 64 bits, in the
    shape that the arguments have together.
    """
    checked = [] if is_yearly is None else [is_yearly]
    steps = {
        ROUND_HALF_UP: lambda rows: round_half_up(amount[rows]),
        DROP_CENTS: lambda rows: drop_cents(amount[rows], *[x[rows] for x in checked]),
        DROP_STORED_CENTS: lambda rows: drop_cents(amount[rows], is_yearly=False),
        ROUND_TO_CENTS: lambda rows: round_to_cents(amount[rows]),
    }
    # Compare before broadcasting: a Python list isn't equal to any method.
    is_step = [method == step for step in steps]
    arrays = np.broadcast_arrays(amount, *is_step, *checked)
    shape = arrays[0].shape
    amount, *arrays = [np.ravel(array) for array in arrays]
    is_step, checked = arrays[: len(steps)], arrays[len(steps) :]
    rounded = amount.astype(np.float64)
    # A zero below zero, as in 0 * -1, comes back as a plain zero.
    is_amount = (amount != 0) | np.signbit(amount)
    for uses_step, round_amount in zip(is_step, steps.values()):
        rows = np.flatnonzero(is_amount & uses_step)
        if rows.size:
            rounded[rows] = round_amount(rows)
    return rounded.reshape(shape)


def is_calculated(stored, calculated):
    """Whether the stored amount is the model's own calculation, to the cent.

    Compare whole amounts: a share or a rate shrinks a difference of a cent.
    """
    return np.abs(stored - calculated) < HALF_A_CENT


def unless_entered(stored, calculated, corrected):
    """`corrected` where the stored amount is the model's own calculation.

    An amount that was entered directly, or that a reform changed, isn't what the
    model calculates from the amounts underneath, so it stays as stored.
    """
    return where(is_calculated(stored, calculated), corrected, stored)


def round_net_income(net_income, rounding):
    """Round net income as the state does.

    In the states that round every step, income and deductions are whole dollars
    already, unless entered with cents.
    """
    return round_snap_amount(net_income, rounding.net_income)
