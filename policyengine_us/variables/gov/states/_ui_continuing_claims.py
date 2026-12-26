"""Unemployment insurance claims that began before the year being modeled.

A benefit year usually runs past January 1. State law gives its total benefit and its
waiting week once for the whole benefit year. So a year that continues an earlier claim
has to know what the claim was paid before. The helpers here read that from the inputs of
the year before. Kansas and Montana use them.
"""

import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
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


def fits_one_claim(person, period, claim_inputs):
    """Return whether last year's and this year's other inputs fit one claim.

    An earlier benefit year that paid comes before the claim, so it can't be new
    this year. The benefit year's first day sets the base period (K.S.A. 44-703(b),
    MCA 39-51-201(2)), so one claim has the same base period wages in both years.
    ``claim_inputs`` names a state's inputs that stay the same for one claim.
    """
    was_paid = "unemployment_insurance_received_in_prior_benefit_year"
    last_year = period.last_year
    fits = person(was_paid, last_year) | ~person(was_paid, period)
    for name in claim_inputs:
        fits = fits & (person(name, period) == person(name, last_year))
    return fits


def is_last_years_claim(person, period, longest_benefit_year_days, claim_inputs=None):
    """Return whether each claim began earlier and last year's inputs describe it.

    Start days less than 52 weeks apart belong to one claim. A blank day last year
    reads as January 1, but doesn't show which claim that year describes. If a state
    gives ``claim_inputs``, they must fit one claim too (see fits_one_claim). No claim
    carries over from before the first year the model computes.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    began_earlier = np.asarray(days) < 0
    last_year = period.last_year
    if last_year.start.year < FIRST_MODELED_YEAR or not np.any(began_earlier):
        return np.zeros_like(began_earlier)
    last_days = person("unemployment_insurance_benefit_year_start_day", last_year)
    apart = claim_start_dates(
        days, period, longest_benefit_year_days
    ) - claim_start_dates(last_days, last_year, longest_benefit_year_days)
    shortest = np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    same_claim = began_earlier & (np.abs(apart) < shortest)
    is_blank = np.asarray(last_days) == 0
    if claim_inputs is not None and np.any(same_claim & is_blank):
        fits = fits_one_claim(person, period, claim_inputs)
        same_claim = same_claim & (~is_blank | fits)
    return same_claim


def benefits_already_paid(person, period, same_claim, benefit, already_paid, entered):
    """Return what each claim was paid before the period.

    It is zero for a claim that begins in the period. For an earlier one it is the
    amount in the input that ``entered`` names. If that is negative, nothing is entered.
    Then it is last year's ``benefit`` plus last year's ``already_paid``, if
    ``same_claim`` says that last year's inputs describe the claim, and otherwise zero.
    ``benefit``, ``already_paid`` and ``entered`` are the names of a state's variables.
    """
    start_day = person("unemployment_insurance_benefit_year_start_day", period)
    entered_amount = person(entered, period)
    is_entered = entered_amount >= 0
    needs_last_year = same_claim & ~is_entered
    # Ask for the year before only if someone's claim runs over from it. So the
    # chain of years ends where the claims began.
    if np.any(needs_last_year):
        last_year = period.last_year
        paid_by_model = person(benefit, last_year) + person(already_paid, last_year)
    else:
        paid_by_model = 0
    return np.where(
        is_entered & (start_day < 0),
        entered_amount,
        np.where(needs_last_year, paid_by_model, 0),
    )
