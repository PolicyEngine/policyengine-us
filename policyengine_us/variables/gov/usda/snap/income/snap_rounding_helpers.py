from typing import NamedTuple

from policyengine_us.model_api import *

# Values of gov.usda.snap.income.rounding.method.
KEEP_CENTS = 0
ROUND_HALF_UP = 1
DROP_CENTS = 2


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
    # Total medical costs, and the homeless shelter deduction.
    costs: np.ndarray
    # Total shelter costs, before half of income is subtracted.
    shelter_costs: np.ndarray
    # Half of income in the shelter step.
    half_of_income: np.ndarray
    # Gross income when it is compared with the gross income limits.
    gross_limit: np.ndarray


def snap_rounding(spm_unit, period, parameters):
    """The rounding methods of each household's state."""
    p = parameters(period).gov.usda.snap.income.rounding
    state = spm_unit.household("state_code_str", period)
    method = p.method[state]

    def if_listed(states, step_method, otherwise=KEEP_CENTS):
        return where(np.isin(state, states), step_method, otherwise)

    return SnapRounding(
        each_income=if_listed(p.each_income_states, method),
        amount=method,
        remaining_earnings=if_listed(p.remaining_earnings_states, method),
        costs=if_listed(p.nearest_dollar_cost_states, ROUND_HALF_UP, method),
        shelter_costs=if_listed(
            p.shelter_costs.round_half_up_states,
            ROUND_HALF_UP,
            if_listed(p.shelter_costs.drop_cents_states, DROP_CENTS),
        ),
        half_of_income=if_listed(p.half_of_income_states, method),
        gross_limit=if_listed(p.gross_limit_drop_cents_states, DROP_CENTS),
    )


def keep_cents(rounding):
    """The same households with every cent kept, to find their actual income."""
    return SnapRounding(*[np.full_like(step, KEEP_CENTS) for step in rounding])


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


def round_snap_amount(amount, method):
    """Round a monthly SNAP amount by each household's `method`."""
    return select(
        [method == ROUND_HALF_UP, method == DROP_CENTS],
        [round_half_up(amount), np.trunc(np.round(amount, 2))],
        default=amount,
    )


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
