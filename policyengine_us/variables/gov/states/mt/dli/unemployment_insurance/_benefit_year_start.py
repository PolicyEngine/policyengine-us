import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_benefit_year_start,
    read_at_dates,
    with_start_days,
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

# Montana's variables that depend on the day the benefit year began, each after
# the ones it reads.
READ_THE_START_DAY = (
    "mt_ui_meets_base_period_test",
    "mt_ui_weekly_benefit_amount",
    "mt_ui_meets_requalifying_test",
    "mt_ui_monetarily_eligible",
    "mt_ui_weekly_payable",
    "mt_ui_maximum_benefit_amount",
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


def has_new_history(person, period):
    """Return whether an earlier paid benefit year is entered only for this year.

    It comes before the claim, so it can't be new within one claim.
    """
    was_paid = "unemployment_insurance_received_in_prior_benefit_year"
    return person(was_paid, period) & ~person(was_paid, period.last_year)


def fits_one_claim(person, period):
    """Return whether last year's and this year's other inputs fit one claim.

    The claim history can't be new this year. MCA 39-51-201(2) sets the base period
    by the claim's first day, so one claim has the same base period wages in both
    years. The insured wages since an earlier paid benefit year (39-51-2107) are a
    running total, so they can't be lower this year within one claim. A zero can be a
    blank, so only two positive amounts show that. A payment above zero that is entered
    for last year was made before last January 1. This year's claim had not begun by
    then, or was in its unpaid waiting week. Last year can't have more weeks out of work
    than there are from the claim's first day to January 1, rounded up.
    """
    last_year = period.last_year
    fits = ~has_new_history(person, period)
    for wages in BASE_PERIOD_WAGES:
        fits = fits & (person(wages, period) == person(wages, last_year))
    pay_since = "unemployment_insurance_insured_wages_since_prior_benefit_year"
    pay = person(pay_since, period)
    fits = fits & ((pay <= 0) | (pay >= person(pay_since, last_year)))
    fits = fits & (person("mt_ui_benefits_already_paid_reported", last_year) <= 0)
    days = person("unemployment_insurance_benefit_year_start_day", period)
    january_1 = np.datetime64(period.start.date, "D")
    days_before = (january_1 - claim_start_dates(days, period)).astype(int)
    return fits & (person("weeks_unemployed", last_year) <= np.ceil(days_before / 7))


def has_weeks_entered(person, year):
    """Return whether each person's inputs give weeks out of work for the year.

    Zero counts as left out. It can be a blank, because a blank reads as zero once
    anybody in the simulation has weeks_unemployed entered for that year. If nobody
    has, weeks from an earlier year carry over, and they don't count either.
    """
    is_entered = has_input_for_period(person.simulation, "weeks_unemployed", year)
    return is_entered & (person("weeks_unemployed", year) > 0)


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    MCA 39-51-201(3): "A subsequent benefit year may not be established in Montana
    until the expiration of the current benefit year". So start days less than 52
    weeks apart belong to one claim. A blank day last year reads as January 1, but
    doesn't show which claim that year describes, so the other inputs must fit one
    claim too. Without weeks out of work (see has_weeks_entered), last year describes
    no claim. No claim carries over from before the first year the model computes.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    began_earlier = np.asarray(days) < 0
    last_year = period.last_year
    if last_year.start.year < FIRST_MODELED_YEAR or not np.any(began_earlier):
        return np.zeros_like(began_earlier)
    has_weeks = has_weeks_entered(person, last_year)
    last_days = person("unemployment_insurance_benefit_year_start_day", last_year)
    apart = claim_start_dates(days, period) - claim_start_dates(last_days, last_year)
    shortest = np.timedelta64(SHORTEST_BENEFIT_YEAR_DAYS, "D")
    same_claim = began_earlier & has_weeks & (np.abs(apart) < shortest)
    is_blank = np.asarray(last_days) == 0
    if np.any(same_claim & is_blank):
        same_claim = same_claim & (~is_blank | fits_one_claim(person, period))
    return same_claim


def leaves_out_pay_since(person, period):
    """Return whether last year's inputs for each claim lack pay that its weeks need.

    They give a week out of work after an earlier paid benefit year, but no pay since
    that year. mt_ui asks only for weeks in which the claimant had met the MCA
    39-51-2107 test, which needs such pay. So a zero doesn't fit them. It can be a
    blank, because a blank reads as zero once anybody in the simulation has that pay
    entered for last year.
    """
    same_claim = continues_last_years_claim(person, period)
    if not np.any(same_claim):
        return same_claim
    last_year = period.last_year
    pay_since = "unemployment_insurance_insured_wages_since_prior_benefit_year"
    return (
        same_claim
        & person("unemployment_insurance_received_in_prior_benefit_year", last_year)
        # An amount from an earlier year carries over.
        & (person(pay_since, last_year) == 0)
        & (person("weeks_unemployed", last_year) > 0)
    )


def shows_time_before_this_year(person, period):
    """Return whether the inputs show what happened to each claim before January 1.

    They do if the claim was paid by then, or if last year's inputs describe the
    same claim, with wages that give it a weekly benefit amount, and don't leave out
    the pay since an earlier paid benefit year.
    """
    is_shown = person("mt_ui_benefits_already_paid", period) > 0
    same_claim = continues_last_years_claim(person, period)
    if np.any(same_claim):
        last_amount = person("mt_ui_weekly_benefit_amount", period.last_year)
        is_shown = is_shown | (
            same_claim & (last_amount > 0) & ~leaves_out_pay_since(person, period)
        )
    return is_shown


def read_last_year(person, period, parameters, name, same_claim):
    """Return last year's ``name``, right for claims that run over from last year.

    ``same_claim`` marks them. A claim keeps the limits of the day it began (MCA
    39-51-2201(3)). A blank start day last year reads January 1 and its lower limits.
    So the claim's own first day, which this year's inputs give, takes its place. A
    claim that began before last year has January's limits already.
    """
    start_day = "unemployment_insurance_benefit_year_start_day"
    last_year = period.last_year
    value = person(name, last_year)
    first_days = claim_start_dates(person(start_day, period), period)
    january_1 = np.datetime64(last_year.start.date, "D")
    own_days = (first_days - january_1).astype(int) + 1
    needs_own_day = (
        same_claim
        & (np.asarray(person(start_day, last_year)) == 0)
        & (own_days > 0)
        & (person.household("state_code_str", last_year) == "MT")
    )
    if not np.any(needs_own_day):
        return value
    with_own_day = with_start_days(
        person,
        last_year,
        parameters,
        (
            *READ_THE_START_DAY,
            "mt_ui_benefits_already_paid",
            "mt_ui_waiting_weeks",
            "mt_ui",
        ),
        np.where(needs_own_day, own_days, 0),
    )
    return np.where(needs_own_day, with_own_day[name], value)


def had_eligible_week_last_year(person, period, parameters):
    """Return whether last year's inputs show a possible waiting week for each claim."""
    same_claim = continues_last_years_claim(person, period)
    if not np.any(same_claim):
        return same_claim
    # A week pays only an eligible claimant with earnings below the limit. Without
    # both, it was no waiting week either.
    was_eligible = (
        read_last_year(person, period, parameters, "mt_ui_weekly_payable", same_claim)
        > 0
    )
    p = parameters(period).gov.states.mt.dli.unemployment_insurance
    weeks_last_year = person("weeks_unemployed", period.last_year)
    return same_claim & was_eligible & (weeks_last_year >= p.waiting_weeks)


def leaves_waiting_week_open(person, period, parameters):
    """Return whether each claim may have served its waiting week last year or not.

    That is so if last year's inputs give a week out of work and no payment, but leave
    out the earlier paid benefit year that this year's inputs have. Nothing shows then
    whether the claimant met the MCA 39-51-2107 test by that week, as a waiting week
    needs. It is also so if they give only that week and leave out the pay since the
    earlier paid year. With more weeks, the claim may have been paid too.
    """
    is_open = leaves_out_pay_since(person, period)
    if np.any(is_open):
        p = parameters(period).gov.states.mt.dli.unemployment_insurance
        weeks_last_year = person("weeks_unemployed", period.last_year)
        is_open = is_open & (weeks_last_year <= p.waiting_weeks)
    had_week = had_eligible_week_last_year(person, period, parameters)
    if np.any(had_week):
        is_open = is_open | (had_week & has_new_history(person, period))
    if not np.any(is_open):
        return is_open
    was_paid = person("mt_ui_benefits_already_paid", period) > 0
    return is_open & ~was_paid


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
