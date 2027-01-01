import numpy as np
from policyengine_core.periods import YEAR

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    household_entries,
    typed_by_person,
)
from policyengine_us.variables.household.income.person.capital_gains._entered_cents import (
    entered_amount,
    sum_of_entered_amounts,
)

TOTAL = "capital_gains"
DISTRIBUTIONS = "non_sch_d_capital_gains"
SHORT_TERM = "short_term_capital_gains"
LONG_TERM = "long_term_capital_gains"
# For each holding period, named by the input for its gains: where a person
# enters what is left of their own loss or of a loss whose origin isn't entered.
LEFT = {
    SHORT_TERM: ["own_short_term_capital_loss_carryover"],
    LONG_TERM: [
        "long_term_capital_loss_carryover",
        "own_long_term_capital_loss_carryover",
    ],
}
# All inputs, with the one for a loss from a terminated estate or trust.
PARTS = {
    SHORT_TERM: [
        *LEFT[SHORT_TERM],
        "estate_or_trust_short_term_capital_loss_carryover",
    ],
    LONG_TERM: [
        *LEFT[LONG_TERM],
        "estate_or_trust_long_term_capital_loss_carryover",
    ],
}
TERM = {part: term for term, parts in PARTS.items() for part in parts}
OTHER = {SHORT_TERM: LONG_TERM, LONG_TERM: SHORT_TERM}


def carryover_from_entries(person, period, parameters, term):
    """The carryover of one holding period from all of its inputs.

    The gains of the holding period, `term`, include the carryover as a loss.
    Core projects every input to later years that have no entry, each on its
    own. In a household's entries, a projected carryover counts only while the
    loss can still be there:

    1. A later entry of what is left replaces every earlier entry of the holding
       period. What is left of an estate's or trust's loss is the person's own
       carryover after the first year (26 U.S.C. 642(h)(1) and 1212(b)(1)). A
       later loss from an estate or trust is another loss, so it replaces only
       an earlier one of the same input.
    2. The projected amounts of a return count up to the part of its last net
       loss that nobody has entered as left. Only the excess of a year's losses,
       the carryovers among them, over its gains carries over (26 U.S.C.
       1212(b)(1)), and spouses who file together carry over their return's (26
       CFR 1.1212-1(c)(1)(ii)). It is divided by their own losses, as when they
       file apart afterwards (26 CFR 1.1212-1(c)(1)(iv)). The deduction of up to
       $3,000 a year doesn't come off, because it depends on taxable income.
       Where gains took a person's carryover up, its amount only stands for
       another loss of the return. It ends once the entries can be all that is
       left: they cover each loss in it, and reach the net loss less that
       deduction.
    3. A loss drops out with the gains that include it. Core sets blank gains to
       zero once another person enters some, and it doesn't project a
       capital_gains total.

    A dataset's records stand for similar people in later years, not for the
    same person a year on. Its projected amounts count, unless rule 1 replaces
    them. So do the amounts of a calculation that doesn't list its people, or that
    has an entry for a year before the first one the model covers.
    """
    amounts = {part: entered_amount(person(part, period)) for part in PARTS[term]}
    if not any(np.any(amount) for amount in amounts.values()):
        return np.zeros(person.count)
    entered = {part: _has_amount(person, part, period) for part in PARTS[term]}
    # Without a projected amount, the earlier years don't matter.
    years = []
    if _lists_people(person) and any(
        np.any(amount[~entered[part]]) for part, amount in amounts.items()
    ):
        years = _entry_years(person, period)
    if years and years[0].start.year >= FIRST_MODELED_YEAR:
        shares = _shares_left(person, years, parameters)
    else:
        enters_left = np.any([entered[part] for part in LEFT[term]], axis=0)
        shares = {part: entered[part] | ~enters_left for part in PARTS[term]}
    return sum(shares[part] * amount for part, amount in amounts.items())


def net_gains_from_entries(person, period):
    """A person's net gain or loss of the year, before distributions.

    A total that the person entered for the year counts, zero included: an
    earlier year's short-term or long-term gains can still project to this
    year. The person's own parts count where capital_gains is zero only because
    another person entered it.
    """
    return np.where(
        _counts_total(person, period),
        entered_amount(person(TOTAL, period)),
        sum_of_entered_amounts(person, period, [SHORT_TERM, LONG_TERM]),
    )


def _counts_total(person, period):
    """Who has a capital_gains total that counts instead of its parts."""
    return person("uses_entered_capital_gains", period) | _entered_or_stored(
        person, TOTAL, period
    )


def _shares_left(person, years, parameters):
    """For each input, the share of its amount that can still be there."""
    period = years[-1]
    nobody = np.zeros(person.count, dtype=bool)
    counts = {part: nobody for part in TERM}
    # Whose amount the gains of the return's last year with gains include.
    in_loss = {part: nobody for part in TERM}
    taken_up = {part: nobody for part in TERM}
    gains_follow = {part: ~nobody for part in TERM}
    gains_project = {term: nobody for term in PARTS}
    # The return's net loss of that year, as entered and as projected, and the
    # least that the yearly deductions can leave of it.
    loss = {term: np.zeros(person.count) for term in PARTS}
    projected_loss = loss
    least_left = np.zeros(person.count)
    # Each person's part of it, by their own losses.
    own_part = {term: np.zeros(person.count) for term in PARTS}
    previous = None
    for year in years:
        if previous is not None:
            limit = parameters(previous).gov.irs.ald.loss.capital.max.JOINT
            least_left = least_left - limit * (year.start.year - previous.start.year)
            projected_loss = {
                term: amount * _growth(parameters, term, previous, year)
                for term, amount in projected_loss.items()
            }
        previous = year
        entered = {part: _has_amount(person, part, year) for part in TERM}
        all_is_entered = _left_is_entered(
            person, year, entered, loss, own_part, least_left
        )
        for part, term in TERM.items():
            enters_left = np.any([entered[name] for name in LEFT[term]], axis=0)
            ends = enters_left | taken_up[part] & all_is_entered
            counts[part] = entered[part] | counts[part] & ~ends
            in_loss[part] = in_loss[part] & ~entered[part]
            taken_up[part] = taken_up[part] & ~entered[part]
        enters_total = _enters_gains(person, TOTAL, year)
        enters_gains = {term: _enters_gains(person, term, year) for term in PARTS}
        for term, who in enters_gains.items():
            set_to_zero = who.any() & ~who & gains_project[term]
            gains_project[term] = who | gains_project[term] & ~set_to_zero
            for part in PARTS[term]:
                # A total doesn't project, and blank parts don't include the loss.
                gains_follow[part] = (
                    who | entered[part] | gains_follow[part] & ~set_to_zero
                ) & (gains_project[term] | ~enters_total)
        if year == period:
            # A total entered for the year includes the loss.
            gains_follow = {p: who | enters_total for p, who in gains_follow.items()}
            break
        gains = _gains_of_year(person, year)
        net_gains = gains[SHORT_TERM] + gains[LONG_TERM]
        enters_any_gains = (
            enters_total
            | enters_gains[SHORT_TERM]
            | enters_gains[LONG_TERM]
            | _enters_gains(person, DISTRIBUTIONS, year)
        )
        # Without an entry of gains, the year doesn't tell.
        tells = _on_return(person, enters_any_gains, year) > 0
        net_loss = _net_loss(person, year, gains)
        loss = {t: np.where(tells, net_loss[t], loss[t]) for t in PARTS}
        projected_loss = {
            t: np.where(tells, net_loss[t], projected_loss[t]) for t in PARTS
        }
        least_left = np.where(tells, sum(net_loss.values()), least_left)
        for term in PARTS:
            own_loss = np.maximum(0, -gains[term])
            part = _ratio(own_loss, _on_return(person, own_loss, year))
            own_part[term] = np.where(tells, part, own_part[term])
        in_parts = ~_counts_total(person, year)
        for part, term in TERM.items():
            in_loss[part] = in_loss[part] | tells
            # A total doesn't tell which holding period's gains took a loss up.
            taken_up[part] = taken_up[part] | enters_any_gains & (
                (np.round(net_gains, 2) >= 0)
                | in_parts & (np.round(gains[term], 2) >= 0)
            )
    # A loss projects with the gains that include it, and keeps its dollars once
    # the return's gains of the year are entered.
    loss = {
        term: np.where(
            _on_return(person, enters_total | enters_gains[term], period) > 0,
            loss[term],
            projected_loss[term],
        )
        for term in PARTS
    }
    amounts = {part: entered_amount(person(part, period)) for part in TERM}
    open_loss, projected, kept = {}, {}, {}
    for term, parts in PARTS.items():
        since = sum(amounts[p] * (counts[p] & ~in_loss[p]) for p in LEFT[term])
        open_loss[term] = np.maximum(0, loss[term] - _on_return(person, since, period))
        projected[term] = sum(
            amounts[p] * (counts[p] & in_loss[p] & gains_follow[p]) for p in parts
        )
        kept[term] = _on_return(person, projected[term], period)
    shares = {}
    for term, parts in PARTS.items():
        other = OTHER[term]
        most = open_loss[term] + np.maximum(0, open_loss[other] - kept[other])
        # Each person's amount stands for their own part of the loss first, and
        # then for what the return's other amounts leave open.
        first = np.minimum(projected[term], open_loss[term] * own_part[term])
        rest = projected[term] - first
        rest_open = np.maximum(0, most - _on_return(person, first, period))
        second = rest * _ratio(rest_open, _on_return(person, rest, period))
        fits = _fits(kept[term], most)
        share = np.where(fits, 1, _ratio(first + second, projected[term]))
        for part in parts:
            limit = np.where(in_loss[part], share, 1)
            shares[part] = counts[part] * gains_follow[part] * limit
    return shares


def _growth(parameters, term, earlier, later):
    """How much core's projection of a holding period's gains and losses grows."""
    before, after = [
        parameters(year).calibration.gov.irs.soi[f"{term}_per_capita"]
        for year in (earlier, later)
    ]
    return after / before


def _fits(amount, most):
    """Whether an amount is within a limit, in the precision of stored amounts.

    Storing an entry, its growth and their product rounds each by up to 1/2**24.
    """
    return amount <= most + amount * 3 / 2**24


def _ratio(amount, whole):
    """An amount as a share of a whole that it is part of, and zero of nothing."""
    return amount / np.where(whole > 0, whole, 1)


def _net_loss(person, year, gains):
    """A return's net loss of each holding period that carries over.

    Each is net of the other holding period's gain (26 U.S.C. 1212(b)(1)(A) and
    (B)).
    """
    net = {term: _on_return(person, amount, year) for term, amount in gains.items()}
    return {
        term: np.maximum(0, -net[term] - np.maximum(0, net[OTHER[term]]))
        for term in PARTS
    }


def _left_is_entered(person, year, entered, loss, own_part, least_left):
    """Whether a return's entries of what is left can be all that is left.

    They have to reach the least that must be left, and to cover each holding
    period with a loss. Zero covers only a loss of the person who enters it: it
    says nothing about the other holding period or the spouse.
    """
    enters_any, covers_all, total = False, True, 0
    for term, left in LEFT.items():
        enters = np.any([entered[part] for part in left], axis=0)
        amount = np.zeros(person.count)
        for part in left:
            amount += np.where(entered[part], entered_amount(person(part, year)), 0)
        covers = enters & ((amount > 0) | (own_part[term] > 0))
        enters_any = enters_any | enters
        covers_all = covers_all & (
            (loss[term] <= 0) | (_on_return(person, covers, year) > 0)
        )
        total = total + amount
    reaches = np.round(_on_return(person, total, year) - least_left, 2) >= 0
    return (_on_return(person, enters_any, year) > 0) & covers_all & reaches


def _gains_of_year(person, year):
    """A person's net gain or loss of each holding period.

    Distributions are long-term. A capital_gains total doesn't tell the holding
    period, and counts as long-term.
    """
    distributions = np.maximum(0, person(DISTRIBUTIONS, year))
    short_term = np.where(
        _counts_total(person, year), 0, entered_amount(person(SHORT_TERM, year))
    )
    net_gains = net_gains_from_entries(person, year) + distributions
    return {SHORT_TERM: short_term, LONG_TERM: net_gains - short_term}


def _on_return(person, amount, year):
    """Spouses' amounts together, and a dependent's own."""
    filer = person("is_tax_unit_head_or_spouse", year)
    return np.where(filer, person.tax_unit.sum(filer * amount), amount)


def _entry_years(person, period):
    """The earlier years with an entry, in order, and then the year itself."""
    simulation = person.simulation
    names = [*TERM, *PARTS, TOTAL, DISTRIBUTIONS]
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


def _lists_people(person):
    """Whether the calculation has a household's entries, person by person."""
    return bool(household_entries(person).get("people"))


def _entered(person, name, year):
    """Who has an entry of their own for the year, typed in or on a chart."""
    if not _lists_people(person):
        return np.zeros(person.count, dtype=bool)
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


def _entered_or_stored(person, name, year):
    """Who has an entry for the year, and everyone if an array was stored."""
    entered = _entered(person, name, year)
    if entered.any():
        return entered
    names = {name, PRE_RESPONSE_INPUTS.get(name, name)}
    stored = any(has_input_for_period(person.simulation, n, year) for n in names)
    return np.full(person.count, stored)


def _enters_gains(person, name, year):
    """Who has an entry of gains for the year, and everyone if an array was stored.

    The branches that measure behavioral responses store the gains of the year,
    projected ones among them. So only the calculation's own inputs count.
    """
    entered = _entered(person, name, year)
    if entered.any():
        # An array stored over the entries can hold gains for anyone. Its zero
        # looks like the one that core stores for a blank.
        return entered | (person(name, year) != 0)
    get_holder = person.simulation.get_holder
    names = {name, PRE_RESPONSE_INPUTS.get(name, name)}
    stored = any(year in get_holder(n).get_input_periods("default") for n in names)
    return np.full(person.count, stored)


def _has_amount(person, part, year):
    """Who has a carryover amount of their own for the year."""
    entered = _entered_or_stored(person, part, year)
    # An array stored over the entries can hold an amount for anyone.
    return entered | (person(part, year) != 0) if entered.any() else entered
