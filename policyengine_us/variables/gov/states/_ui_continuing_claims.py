"""Unemployment insurance claims that began before the year being modeled.

A benefit year usually runs past January 1. State law gives its total benefit and its
waiting week once for the whole benefit year. So a year that continues an earlier claim
has to know what the claim was paid before. The helpers here read that from the inputs of
the year before. Kansas and Montana use them.
"""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    with_start_days,
)

# The first days of two benefit years of one claimant are at least 52 weeks apart.
# Kansas: a benefit year lasts "one full year" from a Sunday, and the next one begins on
# the Sunday of the week of the next claim (K.S.A. 44-703(d)). Montana: a benefit year has
# at least 52 weeks, and the next one can't begin before it ends (MCA 39-51-201(3)).
SHORTEST_BENEFIT_YEAR_DAYS = 52 * 7


def claim_start_dates(days, period, longest_benefit_year_days):
    """Return the first day of each claim's benefit year.

    A negative day counts back from the period's first day, so -208 in 2027 is
    June 7, 2026. It goes back longest_benefit_year_days at most, because a benefit
    year that began earlier has ended.
    """
    # This checks the days, and gives the period's first day for a negative one.
    dates = benefit_year_start_dates(days, period)
    days_back = np.clip(np.asarray(days), -longest_benefit_year_days, 0)
    return dates + days_back.astype("timedelta64[D]")


def has_new_history(
    person, period, history=("unemployment_insurance_received_in_prior_benefit_year",)
):
    """Return whether an earlier benefit year is entered only for this year.

    It comes before the claim, so it can't be new within one claim. ``history`` names
    the yes-or-no inputs that show it: by default, the one for a year that paid.
    """
    is_new = False
    for name in history:
        is_new = is_new | (person(name, period) & ~person(name, period.last_year))
    return is_new


def fits_one_claim(
    person, period, claim_inputs, paid_entered, longest_benefit_year_days
):
    """Return whether last year's and this year's other inputs fit one claim.

    An earlier benefit year that paid can't be new this year (see has_new_history). The
    benefit year's first day sets the base period (K.S.A. 44-703(b), MCA 39-51-201(2)),
    so one claim has the same base period wages in both years. ``claim_inputs`` names a
    state's inputs that stay the same for one claim. The insured wages since an earlier
    benefit year are a running total, so they can't be lower this year within one claim.
    A zero can be a blank, so only two positive amounts show that. ``paid_entered`` names
    the state's input for what a claim was paid before January 1. An amount above zero
    entered there for last year was paid before last January 1. This year's claim had not
    begun by then, or was in its unpaid waiting week. Last year can't have more weeks out
    of work than there are from the claim's first day to January 1, rounded up.
    """
    last_year = period.last_year
    fits = ~has_new_history(person, period)
    for name in claim_inputs:
        fits = fits & (person(name, period) == person(name, last_year))
    pay_since = "unemployment_insurance_insured_wages_since_prior_benefit_year"
    pay = person(pay_since, period)
    fits = fits & ((pay <= 0) | (pay >= person(pay_since, last_year)))
    fits = fits & (person(paid_entered, last_year) <= 0)
    days = person("unemployment_insurance_benefit_year_start_day", period)
    first_days = claim_start_dates(days, period, longest_benefit_year_days)
    january_1 = np.datetime64(period.start.date, "D")
    days_before = (january_1 - first_days).astype(int)
    return fits & (person("weeks_unemployed", last_year) <= np.ceil(days_before / 7))


def has_weeks_entered(person, year):
    """Return whether each person's inputs give weeks out of work for the year.

    Zero counts as left out. It can be a blank, because a blank reads as zero once
    anybody in the simulation has weeks_unemployed entered for that year. If nobody
    has, weeks from an earlier year carry over, and they don't count either.
    """
    is_entered = has_input_for_period(person.simulation, "weeks_unemployed", year)
    return is_entered & (person("weeks_unemployed", year) > 0)


def is_last_years_claim(person, period, longest_benefit_year_days, fits, is_entered):
    """Return whether each claim began earlier and last year's inputs describe it.

    Start days less than 52 weeks apart belong to one claim. A blank day last year
    reads as January 1, but doesn't show which claim that year describes. So then
    ``fits(person, period)`` must hold too: whether the state's other inputs fit one
    claim. ``is_entered(person, last_year)`` returns whether each person's inputs show
    last year. If they don't, it describes no claim, whatever others in the simulation
    have entered. No claim carries over from before the first year the model computes.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    began_earlier = np.asarray(days) < 0
    last_year = period.last_year
    if last_year.start.year < FIRST_MODELED_YEAR or not np.any(began_earlier):
        return np.zeros_like(began_earlier)
    shows_last_year = is_entered(person, last_year)
    last_days = person("unemployment_insurance_benefit_year_start_day", last_year)
    apart = claim_start_dates(
        days, period, longest_benefit_year_days
    ) - claim_start_dates(last_days, last_year, longest_benefit_year_days)
    shortest = np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    same_claim = began_earlier & shows_last_year & (np.abs(apart) < shortest)
    is_blank = np.asarray(last_days) == 0
    if np.any(same_claim & is_blank):
        same_claim = same_claim & (~is_blank | fits(person, period))
    return same_claim


def read_last_year(
    person,
    period,
    parameters,
    name,
    same_claim,
    state_code,
    variables,
    longest_benefit_year_days,
    history=(),
    history_is_new=False,
):
    """Return last year's ``name``, right for claims that run over from last year.

    ``same_claim`` marks them. A claim keeps the limits of the day it began. A blank
    start day last year reads January 1 and its lower limits. So the claim's own first
    day, which this year's inputs give, takes its place. A claim that began before last
    year has January's limits already.

    ``history_is_new`` marks claims with a claim history, or a part of it, that is entered
    only for this year. Last year then takes this year's values of the inputs in
    ``history``.
    ``variables`` names the state's yearly variables that depend on these inputs, each
    after the ones it reads.
    """
    start_day = "unemployment_insurance_benefit_year_start_day"
    last_year = period.last_year
    value = person(name, last_year)
    first_days = claim_start_dates(
        person(start_day, period), period, longest_benefit_year_days
    )
    january_1 = np.datetime64(last_year.start.date, "D")
    own_days = (first_days - january_1).astype(int) + 1
    is_blank = np.asarray(person(start_day, last_year)) == 0
    is_incomplete = (
        same_claim
        & (is_blank | history_is_new)
        & (own_days > 0)
        & (person.household("state_code_str", last_year) == state_code)
    )
    if not np.any(is_incomplete):
        return value
    completed = with_start_days(
        person,
        last_year,
        parameters,
        variables,
        np.where(is_incomplete, own_days, 0),
        {entry: person(entry, period) for entry in history},
    )
    return np.where(is_incomplete, completed[name], value)


def benefits_already_paid(
    person, period, same_claim, read_benefit, already_paid, entered
):
    """Return what each claim was paid before the period.

    It is zero for a claim that begins in the period. For an earlier one it is the
    amount in the input that ``entered`` names. If that is negative, nothing is entered.
    Then it is last year's benefit plus last year's ``already_paid``, if ``same_claim``
    says that last year's inputs describe the claim, and otherwise zero.
    ``read_benefit`` takes the claims that need last year's benefit and returns it.
    ``already_paid`` and ``entered`` are the names of a state's variables.
    """
    start_day = person("unemployment_insurance_benefit_year_start_day", period)
    entered_amount = person(entered, period)
    is_entered = entered_amount >= 0
    needs_last_year = same_claim & ~is_entered
    # Ask for the year before only if someone's claim runs over from it. So the
    # chain of years ends where the claims began.
    if np.any(needs_last_year):
        paid_by_model = read_benefit(needs_last_year) + person(
            already_paid, period.last_year
        )
    else:
        paid_by_model = 0
    return np.where(
        is_entered & (start_day < 0),
        entered_amount,
        np.where(needs_last_year, paid_by_model, 0),
    )
