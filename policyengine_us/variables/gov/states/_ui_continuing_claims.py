"""Unemployment insurance claims that began before the year being modeled.

A benefit year usually runs past January 1. State law gives its total benefit and its
waiting week once for the whole benefit year. So a year that continues an earlier claim
has to know what the claim was paid before. The helpers here read that from the inputs of
the year before. Kansas, Montana, New Jersey, South Dakota and Utah use them.
"""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
)

# The first days of two benefit years of one claimant are at least 52 weeks apart.
# Kansas: a benefit year lasts "one full year" from a Sunday, and the next one begins on
# the Sunday of the week of the next claim (K.S.A. 44-703(d)). Montana: a benefit year has
# at least 52 weeks, and the next one can't begin before it ends (MCA 39-51-201(3)).
# New Jersey's benefit year lasts 364 days (N.J.S.A. 43:21-19(d)), and Utah's 52 weeks
# (Utah Code § 35A-4-201(2)).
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


def has_weeks_entered(person, year):
    """Return whether each person's inputs give weeks out of work for the year.

    Zero counts as left out. It can be a blank, because a blank reads as zero once
    anybody in the simulation has weeks_unemployed entered for that year. If nobody
    has, weeks from an earlier year carry over, and they don't count either.
    """
    is_entered = has_input_for_period(person.simulation, "weeks_unemployed", year)
    return is_entered & (person("weeks_unemployed", year) > 0)


def is_last_years_claim(person, period, longest_benefit_year_days, is_entered):
    """Return whether each claim began earlier and last year's inputs describe it.

    Start days less than 52 weeks apart belong to one claim. If last year's day is
    blank, nothing shows which claim that year describes, whatever else is entered for
    it.
    ``is_entered(person, last_year)`` returns whether each person's inputs show last
    year. If they don't, it describes no claim either. No claim carries over from before
    the first year the model computes.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    began_earlier = np.asarray(days) < 0
    last_year = period.last_year
    if last_year.start.year < FIRST_MODELED_YEAR or not np.any(began_earlier):
        return np.zeros_like(began_earlier)
    last_days = person("unemployment_insurance_benefit_year_start_day", last_year)
    has_day = np.asarray(last_days) != 0
    apart = claim_start_dates(
        days, period, longest_benefit_year_days
    ) - claim_start_dates(last_days, last_year, longest_benefit_year_days)
    shortest = np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    same_claim = began_earlier & has_day & (np.abs(apart) < shortest)
    return same_claim & is_entered(person, last_year)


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
