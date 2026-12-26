import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_benefit_year_start,
    read_at_dates,
)

# MCA 39-51-201(3): a benefit year has 52 weeks, or 53 if a new claim would
# otherwise share a quarter with the old one's base period. So one that is still
# running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 53 * 7
SHORTEST_BENEFIT_YEAR_DAYS = 52 * 7

BASE_PERIOD_WAGES = (
    "mt_ui_high_quarter_wages",
    "mt_ui_second_high_quarter_wages",
    "mt_ui_base_period_wages",
)


def claim_start_dates(days, period):
    """Return the first day of each claim's benefit year.

    A negative day counts back from the period's first day, so -208 in 2027 is
    June 7, 2026.
    """
    # This checks the days, and gives the period's first day for a negative one.
    dates = benefit_year_start_dates(days, period)
    days_back = np.clip(np.asarray(days), -LONGEST_BENEFIT_YEAR_DAYS, 0)
    return dates + days_back.astype("timedelta64[D]")


def fits_one_claim(person, period):
    """Return whether last year's and this year's other inputs fit one claim.

    An earlier benefit year that paid comes before the claim, so it can't be new
    this year. MCA 39-51-201(2) sets the base period by the claim's first day, so
    one claim has the same base period wages in both years.
    """
    was_paid = "unemployment_insurance_received_in_prior_benefit_year"
    last_year = period.last_year
    fits = person(was_paid, last_year) | ~person(was_paid, period)
    for wages in BASE_PERIOD_WAGES:
        fits = fits & (person(wages, period) == person(wages, last_year))
    return fits


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    MCA 39-51-201(3): "A subsequent benefit year may not be established in Montana
    until the expiration of the current benefit year". So start days less than 52
    weeks apart belong to one claim. A blank day last year reads as January 1, but
    doesn't show which claim that year describes, so the other inputs must fit one
    claim too. No claim carries over from before the first year the model computes.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    began_earlier = np.asarray(days) < 0
    last_year = period.last_year
    if last_year.start.year < FIRST_MODELED_YEAR or not np.any(began_earlier):
        return np.zeros_like(began_earlier)
    last_days = person("unemployment_insurance_benefit_year_start_day", last_year)
    apart = claim_start_dates(days, period) - claim_start_dates(last_days, last_year)
    shortest = np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    same_claim = began_earlier & (np.abs(apart) < shortest)
    is_blank = np.asarray(last_days) == 0
    if np.any(same_claim & is_blank):
        same_claim = same_claim & (~is_blank | fits_one_claim(person, period))
    return same_claim


def shows_time_before_this_year(person, period):
    """Return whether the inputs show what happened to each claim before January 1.

    They do if the claim was paid by then, or if last year's inputs describe the
    same claim, with wages that give it a weekly benefit amount.
    """
    is_shown = person("mt_ui_benefits_already_paid", period) > 0
    same_claim = continues_last_years_claim(person, period)
    if np.any(same_claim):
        last_amount = person("mt_ui_weekly_benefit_amount", period.last_year)
        is_shown = is_shown | (same_claim & (last_amount > 0))
    return is_shown


def read_at_claim_start(person, period, parameters, read):
    """Return each person's ``read`` of the parameters on their claim's first day.

    It is read_at_benefit_year_start, plus claims that continue from the year
    before (see claim_start_dates). No date is before the first year the model
    computes, where Montana's amounts have no value. ``read`` follows the
    contract of read_at_dates.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if not np.any(days < 0):
        return read_at_benefit_year_start(person, period, parameters, read)
    dates = np.maximum(
        claim_start_dates(days, period),
        np.datetime64(f"{FIRST_MODELED_YEAR}-01-01", "D"),
    )
    return read_at_dates(dates, parameters, read)
