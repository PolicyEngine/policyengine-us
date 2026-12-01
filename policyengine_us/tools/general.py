from policyengine_core.model_api import *
from policyengine_core.periods import period as to_period
from policyengine_core.projectors import Projector
from policyengine_us.entities import *
from policyengine_us.tools.branched_simulation import BranchedSimulation
from policyengine_us.tools.period_branch import (
    get_branch_for_period,
    get_override_branch,
)
from pathlib import Path
from fractions import Fraction
import pandas as pd
from policyengine_us.typing import Formula

USD = "currency-USD"


def round_to_cents(amount):
    """Round a dollar amount to whole cents, as a float64 array.

    Inputs are stored as float32, which holds most cent amounts only
    approximately. A sum of several of them can land a fraction of a cent
    above or below the whole-cent total they represent: three balances
    entered as 178.57, 1,547.79 and 273.64 add to 2,000.0001 in float32.
    Rounding the sum before an exact-limit comparison compares the total the
    inputs represent, so a split of a total among accounts or people passes
    or fails the limit as the total does.
    """
    return np.round(np.asarray(amount, dtype=np.float64), 2)


def has_whole_cents(amount):
    """Check whether each stored value represents a whole number of cents."""
    amount = np.asarray(amount)
    return amount == round_to_cents(amount).astype(amount.dtype)


def meets_limit_with_share(own, excess, divisor, limit):
    """Compare own resources plus an exact share of parental excess with a limit.

    Own resources, excess and any finite limit use whole cents. The share can
    include fractions of a cent. With float64, 2,048.30 minus 2,000 gives
    48.30000000000018. Adding one third of that to 1,983.90 gives
    2,000.0000000000002. Compare divisor × own + excess with divisor × limit
    in integer cents.

    Positive infinity accepts every share. Negative infinity and NaN reject
    every share.
    """
    own_cents = np.rint(np.asarray(own, dtype=np.float64) * 100).astype(np.int64)
    excess_cents = np.rint(np.asarray(excess, dtype=np.float64) * 100).astype(np.int64)
    limit = np.asarray(limit, dtype=np.float64)
    finite = np.isfinite(limit)
    finite_limits = np.where(finite, limit, 0)
    limit_cents = np.rint(finite_limits * 100).astype(np.int64)
    divisor = np.asarray(divisor).astype(np.int64)
    within_limit = excess_cents <= divisor * (limit_cents - own_cents)
    return np.where(finite, within_limit, np.isposinf(limit))


def decimal_resource_difference(amount, deducted):
    """Subtract decimal amounts exactly for fractional-cent resource reforms."""
    return np.array(
        [
            Fraction(str(left)) - Fraction(str(right))
            for left, right in zip(amount, deducted)
        ],
        dtype=object,
    )


def meets_limit_after_deeming(own, deemed, limit):
    """Compare an unrounded parental share with the remaining resource limit."""
    with np.errstate(invalid="ignore"):
        own, limit = np.broadcast_arrays(own, limit)
        finite = np.isfinite(own) & np.isfinite(limit)
        whole_cent_limit = has_whole_cents(limit)
        difference = limit - own
        remaining = np.where(whole_cent_limit, round_to_cents(difference), difference)
        fractional = finite & ~whole_cent_limit
        if np.any(fractional):
            remaining[fractional] = decimal_resource_difference(
                limit[fractional], own[fractional]
            )
        return np.where(finite, deemed <= remaining, own + deemed <= limit)


def float32_at_most(amount):
    """The largest float32 at or below each amount.

    Float variables are stored as float32, and the nearest float32 can lie
    above the amount: a share of 100.01 is stored as 100.010002, so own
    resources of 1,899.99 plus that share exceed a 2,000 limit that the
    exact total meets. Storing the float32 at or below the amount never
    fails a total that meets the limit. A total over a whole-cent limit
    exceeds it by at least a cent divided by the share's divisor, which is
    more than float32's step for any share below 2**11 dollars and divisor
    below 80, so there the comparison stays exact both ways.
    """
    amount = np.asarray(amount, dtype=np.float64)
    nearest = amount.astype(np.float32)
    below = np.nextafter(nearest, np.float32(-np.inf))
    return np.where(nearest.astype(np.float64) > amount, below, nearest)


def has_input_for_period(simulation, variable, period):
    """Whether the visible array for this exact period was set as an input.

    A nearer branch's stored value shadows its ancestors. Inputs from sibling
    branches or other periods do not apply. Only finite definition periods
    are supported.

    Core versions before 3.32.27 can retain an input key after deletion. If
    that value has already been recalculated, this read-only check cannot
    distinguish it from a supplied value. Core 3.32.27 fixes this in #561.
    """
    period = to_period(period)
    holder = simulation.get_holder(variable)
    if holder.variable.definition_period == ETERNITY:
        raise ValueError("has_input_for_period does not support eternal variables.")
    if holder.variable.is_neutralized:
        return False
    stored_keys = set(holder.get_known_branch_periods())
    input_keys = getattr(simulation, "_user_input_keys", set())
    for branch_name in simulation._get_visible_branch_names():
        if (branch_name, period) in stored_keys:
            return (variable, branch_name, period) in input_keys
    return False


def earliest_input_year(simulation):
    """The earliest year for which the simulation holds a supplied input.

    Supplied inputs are the values ``set_input`` stored, from a dataset, a
    situation, or a branch this simulation reads, and still stores. Core
    records them apart from the values formulas calculate, so the answer does
    not depend on what has been calculated. Inputs for an eternal variable
    have no year and are skipped. Returns None when there are none.

    Before this year every input reads as its default: a variable is carried
    over or uprated only from a period it is known in, never back from a
    later one.

    Inputs of a variable the tax-benefit system no longer has, or has
    neutralized, are skipped: they are never read. Social Security calculator
    records and output overrides are also skipped: a historical earnings-test
    amount, COLA decision or calculator result is not a tax-year income return
    for the IRMAA lookback. The four component controls
    ``social_security_retirement_cola_override``,
    ``social_security_disability_cola_override``,
    ``social_security_survivors_cola_override`` and
    ``social_security_dependents_cola_override`` are excluded by exact name
    for the same reason. Legacy ``social_security_*_cola_withheld`` inputs
    still count, preserving their existing income-history behavior. As with
    ``has_input_for_period``, core versions before 3.32.27 can keep
    an input key after the input is deleted, and a value recalculated for
    that period then still counts. Formulas that read this cache their
    result, so inputs set after they have run do not change it.
    """
    visible_branches = set(simulation._get_visible_branch_names())
    variables = simulation.tax_benefit_system.variables
    periods_by_variable = {}
    for variable, branch_name, period in getattr(simulation, "_user_input_keys", ()):
        if (
            branch_name in visible_branches
            and period.unit != ETERNITY
            and not variable.startswith(("ss_calculator_", "ss_calculated_"))
            and variable
            not in (
                "social_security_retirement_cola_override",
                "social_security_disability_cola_override",
                "social_security_survivors_cola_override",
                "social_security_dependents_cola_override",
            )
            and variable in variables
            and not variables[variable].is_neutralized
        ):
            periods_by_variable.setdefault(variable, set()).add((branch_name, period))
    years = [
        period.start.year
        for variable, input_keys in periods_by_variable.items()
        for branch_name, period in input_keys
        & set(simulation.get_holder(variable).get_known_branch_periods())
    ]
    return min(years, default=None)


def tax_unit_non_dep_sum(var, tax_unit, period):
    return tax_unit.sum(
        tax_unit.members(var, period)
        * not_(tax_unit.members("is_tax_unit_dependent", period))
    )


def tax_unit_non_dep_add(tax_unit, period, variables, include_dependents=()):
    """
    Add variables over a tax unit's head and spouse, leaving out dependents.

    Like `add`, but a person-level variable is summed only over members who
    are not tax unit dependents, whose items belong on their own returns
    (irs_gross_income leaves them out of the filer's federal AGI the same
    way). Person-level variables named in `include_dependents` are summed
    over every member: they are the filer's amounts even when recorded on a
    dependent. A variable of any other entity falls back to `add`, so a
    tax-unit-level variable is added as is and must already describe the
    filer's own return. Variables are added in the order given.
    """
    if tax_unit.entity.key != "tax_unit":
        raise ValueError(
            f"tax_unit_non_dep_add needs a tax unit, not a {tax_unit.entity.key}."
        )
    # float32 like the model's values, so the sum rounds as `add`'s does.
    total = np.zeros(tax_unit.count, dtype=np.float32)
    # A person.tax_unit projector reports the underlying tax-unit count,
    # but its calculations and sums return one value per person.
    if isinstance(tax_unit, Projector):
        total = tax_unit.transform_and_bubble_up(total)
    for variable in variables:
        variable_entity = tax_unit.entity.get_variable(
            variable, check_existence=True
        ).entity
        if not variable_entity.is_person:
            total = total + add(tax_unit, period, [variable])
        elif variable in include_dependents:
            total = total + tax_unit.sum(tax_unit.members(variable, period))
        else:
            total = total + tax_unit_non_dep_sum(variable, tax_unit, period)
    return total


def person_share_of_tax_unit_amount(
    person,
    period,
    tax_unit_variable,
    person_variable,
    split_between_spouses=False,
):
    """
    Attribute a tax unit's amount to its members.

    Dependents keep their own person-level amounts, which a tax-unit amount
    describing the filer's return leaves out. The head and spouse get their
    own amounts when those sum to the tax unit's amount. When the tax-unit
    amount differs, as when it is an input or a reform changes its formula,
    the head's and spouse's own amounts are scaled to sum to it; if they have
    no own amounts, the head takes it, or with `split_between_spouses` the
    head and spouse take equal halves, which does not depend on which spouse
    is labelled head. With non-negative own amounts and a non-negative
    tax-unit amount, as for deductions, no share is negative. Every tax unit
    is assumed to have a head.
    """
    # The person-level projector returns tax-unit values for each member.
    tax_unit = person.tax_unit
    own = person(person_variable, period)
    filer = ~person("is_tax_unit_dependent", period)
    filers_own = tax_unit.sum(own * filer)
    amount = tax_unit(tax_unit_variable, period)
    # The tax-unit amount is stored in float32, so compare in its precision.
    matches = amount == filers_own.astype(amount.dtype)
    has_own = filers_own > 0
    scale = np.divide(
        amount,
        filers_own,
        out=np.zeros_like(filers_own, dtype=float),
        where=has_own,
    )
    is_head = person("is_tax_unit_head", period)
    if split_between_spouses:
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        takes_unattributed = head_or_spouse / max_(tax_unit.sum(head_or_spouse), 1)
    else:
        takes_unattributed = is_head
    reconciled = own * scale + takes_unattributed * where(has_own, 0, amount)
    filer_share = where(matches, own, reconciled)
    return where(filer, filer_share, own)


def person_non_dep_add(person, period, variables, include_dependents=()):
    """
    Add person-level variables for each person, leaving out dependents' own.

    Like `add` over people, for per-person amounts that are later pooled into
    the filer's return. A tax unit dependent's own items belong on their own
    return, as irs_gross_income leaves their income off this one, so a
    dependent gets zero for every variable except those named in
    `include_dependents`: the filer's amounts even when recorded on a
    dependent, such as medical expenses the filer paid for them. Variables
    must be person-level; `add` rejects others.
    """
    if not person.entity.is_person:
        raise ValueError(
            f"person_non_dep_add needs a person, not a {person.entity.key}."
        )
    filer = ~person("is_tax_unit_dependent", period)
    total = np.zeros(person.count, dtype=np.float32)
    for variable in variables:
        amount = add(person, period, [variable])
        if variable in include_dependents:
            total = total + amount
        else:
            total = total + filer * amount
    return total


def filer_share(person, period, amounts):
    """
    Each head's or spouse's share of the tax unit's total of `amounts`.

    `amounts` is a person-level array. A tax unit dependent's share is zero,
    as their items belong on their own returns. When the head's and spouse's
    amounts add up to zero or less, they share equally.
    """
    tax_unit = person.tax_unit
    filer = ~person("is_tax_unit_dependent", period)
    filer_amounts = filer * amounts
    total = tax_unit.sum(filer_amounts)
    filers = tax_unit.sum(filer)
    equal = np.divide(
        filer.astype(float),
        filers,
        out=np.zeros_like(filers, dtype=float),
        where=filers > 0,
    )
    proportional = np.divide(
        filer_amounts,
        total,
        out=np.zeros_like(total, dtype=float),
        where=total > 0,
    )
    return where(total > 0, proportional, equal)


def get_itemization_branch(tax_unit, period, itemizes: bool):
    """
    The branch of ``tax_unit``'s simulation that fixes ``tax_unit_itemizes``.

    It is named ``itemizing`` or ``not_itemizing``. When some tax unit repays
    more than $3,000 of claim of right income (26 U.S.C. 1341), the branch
    also takes this simulation's method, ``claim_of_right_credit_applies``, as
    an input, so it never chooses one for itself: with itemizing fixed, a
    branch would choose the method best for that choice, not the method this
    simulation uses. Every caller asks for the same inputs, so they share one
    branch. With no qualifying repayment the method is false everywhere and is
    left out, which keeps the branch sharing this simulation's cache.
    """
    overrides = {"tax_unit_itemizes": np.full(tax_unit.count, itemizes, dtype=bool)}
    if tax_unit("claim_of_right_section_1341_eligible", period).any():
        overrides["claim_of_right_credit_applies"] = tax_unit(
            "claim_of_right_credit_applies", period
        )
    return get_override_branch(
        tax_unit.simulation,
        "itemizing" if itemizes else "not_itemizing",
        period,
        overrides,
    )


def sum_contained_tax_units(var, population, period):
    tax_unit = population.members.tax_unit.reference_entity
    values = tax_unit(var, period)
    is_head = population.members("is_tax_unit_head", period)
    person_level_values = tax_unit.project(values) * is_head
    return population.sum(person_level_values)


infinity = np.inf
select = np.select
where = np.where

PERCENT = "/1"


def variable_alias(name: str, variable_cls: type) -> type:
    """
    Copy a variable class and return a new class.
    """
    class_dict = dict(variable_cls.__dict__)
    class_dict["formula"] = lambda entity, period: entity(variable_cls.__name__, period)
    return type(
        name,
        variable_cls.__bases__,
        class_dict,
    )


def sum_among_non_dependents(variable: str) -> Callable:
    def formula(tax_unit, period, parameters):
        return tax_unit_non_dep_sum(variable, tax_unit, period)

    return formula


def spouse(person: Population, period: int, variable: str) -> ArrayLike:
    values = person(variable, period)
    return (person.marital_unit.sum(values) - values).astype(values.dtype)


def in_state(state):
    def is_eligible(population, period, parameters):
        return population("state_code_str", period) == state

    return is_eligible


def get_next_threshold(values: ArrayLike, thresholds: ArrayLike) -> ArrayLike:
    """
    Return the next threshold in the sequence of thresholds.
    """
    t = np.array(thresholds)
    return t[min_((t <= values.reshape((1, len(values))).T).sum(axis=1), len(t) - 1)]


def get_previous_threshold(values: ArrayLike, thresholds: ArrayLike) -> ArrayLike:
    """
    Return the previous threshold in the sequence of thresholds.
    """
    t = np.array(thresholds)
    return t[max_((t <= values.reshape((1, len(values))).T).sum(axis=1) - 1, 0)]
