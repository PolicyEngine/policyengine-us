import numpy as np
from policyengine_core.periods import YEAR

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)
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


def carryover_from_entries(person, period, gains, parts):
    """The carryover of one holding period, from the inputs in `parts`.

    `gains` is the input that includes the carryover as a loss. Core projects
    every input to later years that have no entry, each on its own. In a
    household's entries, a projected carryover counts only while the loss can
    still be there:

    1. The person's latest year with a carryover entry decides. A loss entered
       as the person's own then isn't added to the same loss that an earlier
       year holds under another input. What is left of an estate's or trust's
       loss is the person's own carryover after the first year (26 U.S.C.
       642(h)(1) and 1212(b)(1)).
    2. A year without a net loss uses the loss up: 26 U.S.C. 1212(b)(1) carries
       over only the excess of the year's losses over its gains.
    3. The gains that include the loss have to come along. Core sets them to
       zero for everyone who left them blank once one person enters them, and
       it doesn't project a capital_gains total.

    A dataset's records stand for similar people in later years, not for the
    same person a year on. Its projected amounts count, unless the dataset has
    another of the inputs for the year. So do the amounts of a calculation that
    doesn't list its people.
    """
    amounts = {part: entered_amount(person(part, period)) for part in parts}
    if not any(np.any(amount) for amount in amounts.values()):
        return np.zeros(person.count)
    entered = {part: _has_amount(person, part, period) for part in parts}
    enters_any = np.any(list(entered.values()), axis=0)
    projects = dict.fromkeys(parts, True)
    if household_entries(person):
        projects = _projecting_parts(person, period, gains, parts)
    return sum(
        np.where(np.where(enters_any, entered[part], projects[part]), amount, 0)
        for part, amount in amounts.items()
    )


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


def _projecting_parts(person, period, gains, parts):
    """For each part, whether an earlier year's entry still counts."""
    projects = {part: np.zeros(person.count, dtype=bool) for part in parts}
    gains_follow = np.ones(person.count, dtype=bool)
    gains_entered_before = np.zeros(person.count, dtype=bool)
    for year in _entry_years(person, period, [*parts, SHORT_TERM, LONG_TERM, TOTAL]):
        enters_gains = _entered(person, gains, year)
        enters_total = _entered(person, TOTAL, year)
        set_to_zero = enters_gains.any() & gains_entered_before & ~enters_gains
        if year == period:
            return {
                part: counts
                & (enters_gains | enters_total | gains_follow & ~set_to_zero)
                for part, counts in projects.items()
            }
        entered = {part: _has_amount(person, part, year) for part in parts}
        enters_any = np.any(list(entered.values()), axis=0)
        remains = ~_used_up(person, year)
        for part in parts:
            projects[part] = (
                np.where(enters_any, entered[part], projects[part]) & remains
            )
        gains_entered_before |= enters_gains
        gains_follow = (enters_any | enters_gains | gains_follow & ~set_to_zero) & (
            gains_entered_before | ~enters_total
        )


def _used_up(person, year):
    """Whether the person's or their return's gains took up every loss.

    Spouses who file together combine their gains and losses (26 CFR
    1.1212-1(c)). Without an entry of gains, the year doesn't tell.
    """
    enters_gains = np.any(
        [_entered(person, name, year) for name in [SHORT_TERM, LONG_TERM, TOTAL]],
        axis=0,
    )
    distributions = np.maximum(0, person("non_sch_d_capital_gains", year))
    own = net_gains_from_entries(person, year) + distributions
    filer = person("is_tax_unit_head_or_spouse", year)
    # person.tax_unit gives each member the return's amount.
    line_16 = filer_schedule_d_lines(person.tax_unit, year).line_16
    return_enters_gains = person.tax_unit.any(filer & enters_gains)
    return (enters_gains & (np.round(own, 2) >= 0)) | (
        filer & return_enters_gains & (np.round(line_16, 2) >= 0)
    )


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
