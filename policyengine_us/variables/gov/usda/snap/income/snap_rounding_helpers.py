from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    HALF_A_CENT,
)

# Values of gov.usda.snap.income.rounding.method.
KEEP_CENTS = 0
ROUND_HALF_UP = 1
DROP_CENTS = 2

# How far a calculation's result can be from the true amount, in steps between
# neighboring 32-bit numbers. A step is $0.00003 at $410 and $0.0005 at $4,100.
MAX_STORAGE_STEPS = 4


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


def snap_rounding(spm_unit, period, parameters):
    """The rounding methods of each household's state."""
    p = parameters(period).gov.usda.snap.income.rounding
    state = spm_unit.household("state_code_str", period)
    method = p.method[state]

    def if_listed(states, step_method, otherwise=KEEP_CENTS):
        return where(np.isin(state, states), step_method, otherwise)

    medical_costs = if_listed(
        p.medical_costs.round_half_up_states, ROUND_HALF_UP, method
    )
    return SnapRounding(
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
    )


def keep_cents(rounding):
    """The same households with every cent kept, to find their actual income.

    The state's own test still decides who gets a standard medical deduction.
    """
    with_cents = SnapRounding(*[np.full_like(step, KEEP_CENTS) for step in rounding])
    return with_cents._replace(medical_test=rounding.medical_test)


def rounds_any_step(rounding):
    """Whether each household's state rounds any amount before net income."""
    return np.any([step != KEEP_CENTS for step in rounding], axis=0)


def round_half_up(amount):
    """Round to whole dollars: 1-49 cents down and 50-99 cents up.

    The rules count whole cents, so the amount is rounded to cents first. That
    also absorbs single-precision error on an exact 50 cents (1,305.50 stored
    as 1,305.4999). A loss rounds by its size.
    """
    cents = np.round(amount, 2)
    return np.sign(cents) * np.floor(np.abs(cents) + 0.5)


def drop_cents(amount):
    """Drop the cents of an amount, toward zero.

    A share of a whole-cent amount can end just under a dollar, and its cents
    drop too: 1,229.99 shared by three is 409.996667, so 409. An amount within
    four storage steps of the next dollar counts as that dollar, so that 410
    stored as 409.99997 stays 410. That can also be a real fraction of a yearly
    amount: 18,467.99 / 12 / 3 is 512.99972 and counts as 513. Above $16,384
    four steps are more than half a cent, so the error stops there: 99,999.99
    stays 99,999.
    """
    size = np.abs(np.asarray(amount, dtype=np.float64))
    steps = MAX_STORAGE_STEPS * np.spacing(size.astype(np.float32))
    return np.sign(amount) * np.floor(size + min_(steps, HALF_A_CENT))


def round_snap_amount(amount, method):
    """Round a monthly SNAP amount by each household's `method`."""
    return select(
        [method == ROUND_HALF_UP, method == DROP_CENTS],
        [round_half_up(amount), drop_cents(amount)],
        default=amount,
    )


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
    """Round net income to whole dollars.

    A state that keeps cents until here rounds to the nearest dollar, 50 cents
    up. In the other states, income and deductions are whole dollars already,
    unless entered with cents.
    """
    return round_snap_amount(
        net_income,
        where(rounding.amount == DROP_CENTS, DROP_CENTS, ROUND_HALF_UP),
    )
