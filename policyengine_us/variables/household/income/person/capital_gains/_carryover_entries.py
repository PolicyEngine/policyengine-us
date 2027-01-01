import numpy as np
from policyengine_core.periods import YEAR

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
    household_entries,
    typed_by_person,
)
from policyengine_us.variables.household.income.person.capital_gains._entered_cents import (
    entered_amount,
    sum_of_entered_amounts,
)

TOTAL = "capital_gains"
SHORT_TERM = "short_term_capital_gains"
LONG_TERM = "long_term_capital_gains"
# Where a person enters what is left of an earlier loss.
LEFT = [
    "long_term_capital_loss_carryover",
    "own_long_term_capital_loss_carryover",
    "own_short_term_capital_loss_carryover",
]


def carryover_from_entries(person, period, gains, own, trust):
    """The carryover of one holding period, from the inputs in `own` and `trust`.

    `own` lists the inputs for the person's own loss and for a loss whose origin
    isn't entered, and `trust` is the input for a loss from a terminated estate
    or trust. `gains` is the input that includes the carryover as a loss. Core
    projects every input to later years that have no entry, each on its own. In
    a household's entries, a projected carryover counts only while the loss can
    still be there:

    1. A later entry in one of the `own` inputs replaces every earlier one. What
       is left of an estate's or trust's loss is the person's own carryover
       after the first year (26 U.S.C. 642(h)(1) and 1212(b)(1)). A later entry
       in `trust` is another loss, so it replaces only an earlier one in
       `trust`.
    2. No more carries over than the year's net loss: the excess of its losses,
       the carryover among them, over its gains (26 U.S.C. 1212(b)(1)). Spouses
       who file together carry over their return's loss (26 CFR
       1.1212-1(c)(1)(ii)). If one spouse's own gains took their carryover up,
       what is left comes from the other's loss. The earlier amount stands for
       it until either of them enters what is left. The deduction of up to
       $3,000 doesn't come off, because it depends on taxable income.
    3. A loss drops out with the gains that include it. Core sets blank gains to
       zero once another person enters some, and it doesn't project a
       capital_gains total.

    A dataset's records stand for similar people in later years, not for the
    same person a year on. Its projected amounts count, unless rule 1 replaces
    them. So do the amounts of a calculation that doesn't list its people.
    """
    parts = [*own, trust]
    amounts = {part: entered_amount(person(part, period)) for part in parts}
    if not any(np.any(amount) for amount in amounts.values()):
        return np.zeros(person.count)
    entered = {part: _has_amount(person, part, period) for part in parts}
    shares = {part: np.ones(person.count) for part in parts}
    # Without a projected amount, the earlier years don't matter.
    if household_entries(person) and any(
        np.any(amount[~entered[part]]) for part, amount in amounts.items()
    ):
        shares = _shares_left(person, period, gains, own, trust)
    shares = _with_later_entries(shares, entered, own)
    return sum(shares[part] * amount for part, amount in amounts.items())


def _with_later_entries(shares, entered, own):
    """The shares that count once the entries of a later year are added."""
    enters_own = np.any([entered[part] for part in own], axis=0)
    return {
        part: np.where(entered[part], 1, np.where(enters_own, 0, share))
        for part, share in shares.items()
    }


def net_gains_from_entries(person, period):
    """A person's net gain or loss of the year, before distributions.

    A total that the person entered for the year counts, zero included: an
    earlier year's short-term or long-term gains can still project to this
    year. The person's own parts count where capital_gains is zero only because
    another person entered it.
    """
    enters_total = person("uses_entered_capital_gains", period) | entered_by_person(
        person, TOTAL, period
    )
    return np.where(
        enters_total,
        entered_amount(person(TOTAL, period)),
        sum_of_entered_amounts(person, period, [SHORT_TERM, LONG_TERM]),
    )


def _shares_left(person, period, gains, own, trust):
    """For each part, the share of the projected amount that can still be there."""
    parts = [*own, trust]
    shares = {part: np.zeros(person.count) for part in parts}
    taken_up = {part: np.zeros(person.count, dtype=bool) for part in parts}
    gains_follow = {part: np.ones(person.count, dtype=bool) for part in parts}
    gains_entered_before = np.zeros(person.count, dtype=bool)
    names = [*parts, *LEFT, SHORT_TERM, LONG_TERM, TOTAL]
    for year in _entry_years(person, period, names):
        enters_gains = _entered(person, gains, year)
        enters_total = _entered(person, TOTAL, year)
        set_to_zero = enters_gains.any() & gains_entered_before & ~enters_gains
        enters_left = np.any([_has_amount(person, name, year) for name in LEFT], axis=0)
        left_is_entered = _on_return(person, enters_left, year) > 0
        shares = {
            part: np.where(taken_up[part] & left_is_entered, 0, share)
            for part, share in shares.items()
        }
        if year == period:
            return {
                part: share
                * (enters_gains | enters_total | gains_follow[part] & ~set_to_zero)
                for part, share in shares.items()
            }
        entered = {part: _has_amount(person, part, year) for part in parts}
        shares = _with_later_entries(shares, entered, own)
        amounts = {part: entered_amount(person(part, year)) for part in parts}
        carryover = sum(shares[part] * amounts[part] for part in parts)
        net_gains, enters_any_gains = _net_gains_of_year(person, year)
        share_left = _share_within_loss(
            carried=_on_return(person, carryover, year),
            net_gains=_on_return(person, net_gains, year),
            enters_gains=_on_return(person, enters_any_gains, year) > 0,
        )
        shares = {part: share * share_left for part, share in shares.items()}
        taken_up = {
            part: taken_up[part] & ~entered[part]
            | enters_any_gains & (np.round(net_gains, 2) >= 0)
            for part in parts
        }
        gains_entered_before |= enters_gains
        gains_follow = {
            part: (entered[part] | enters_gains | gains_follow[part] & ~set_to_zero)
            & (gains_entered_before | ~enters_total)
            for part in parts
        }


def _share_within_loss(carried, net_gains, enters_gains):
    """The share of a return's carryover that its net loss of the year covers.

    Without an entry of gains, the year doesn't tell.
    """
    loss = np.maximum(0, -np.round(net_gains, 2))
    covered = np.round(loss - carried, 2) >= 0
    return np.where(enters_gains & ~covered, loss / np.where(covered, 1, carried), 1)


def _net_gains_of_year(person, year):
    """A person's net gain or loss with distributions, and who entered any gains."""
    enters_gains = np.any(
        [_entered(person, name, year) for name in [SHORT_TERM, LONG_TERM, TOTAL]],
        axis=0,
    )
    distributions = np.maximum(0, person("non_sch_d_capital_gains", year))
    return net_gains_from_entries(person, year) + distributions, enters_gains


def _on_return(person, amount, year):
    """Spouses' amounts together, and a dependent's own."""
    filer = person("is_tax_unit_head_or_spouse", year)
    return np.where(filer, person.tax_unit.sum(filer * amount), amount)


def _entry_years(person, period, names):
    """The earlier years with an entry, in order, and then the year itself."""
    simulation = person.simulation
    stored_names = {*names, *(PRE_RESPONSE_INPUTS.get(name, name) for name in names)}
    years = {
        year
        for name in stored_names
        for year in simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
        if year.unit == YEAR and year.size == 1 and year.start < period.start
    }
    return [*sorted(years, key=lambda year: year.start), period]


def _entered(person, name, year):
    """Who has an entry of their own for the year, typed in or on a chart.

    An amount that is only stored doesn't count, because marginal tax rates
    are measured by raising everyone's stored gains.
    """
    simulation = person.simulation
    names = {name, PRE_RESPONSE_INPUTS.get(name, name)}
    entered = np.any([typed_by_person(person, n, year) for n in names], axis=0)
    for axes in household_entries(person).get("axes") or []:
        for axis in axes:
            when = axis.get("period") or simulation.default_input_period
            if axis["name"] in names and str(when) == str(year):
                entered[axis.get("index", 0)] = True
    # A chart repeats the home.
    return np.tile(entered, person.count // len(entered))


def _has_amount(person, part, year):
    """Who has a carryover amount of their own for the year."""
    if not has_input_for_period(person.simulation, part, year):
        return np.zeros(person.count, dtype=bool)
    if household_entries(person):
        entered = _entered(person, part, year)
        if entered.any():
            return entered | (person(part, year) != 0)
    # A stored array gives everyone an amount.
    return np.ones(person.count, dtype=bool)
