import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    claim_start_dates,
    fits_one_claim,
    has_new_history,
    is_last_years_claim,
)
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    read_last_year as read_claims_last_year,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
    read_at_dates,
)

# MCA 39-51-201(3): a benefit year has 52 weeks, or 53 if a new claim would
# otherwise share a quarter with the old one's base period. So one that is still
# running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 53 * 7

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


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    MCA 39-51-201(3): "A subsequent benefit year may not be established in Montana
    until the expiration of the current benefit year". So start days less than 52
    weeks apart belong to one claim. A blank day last year reads as January 1, but
    doesn't show which claim that year describes, so the other inputs must fit one
    claim too. If nobody in the simulation has weeks_unemployed entered for last
    year, zero included, that year describes no claim. No claim carries over from
    before the first year the model computes.
    """
    return is_last_years_claim(
        person,
        period,
        LONGEST_BENEFIT_YEAR_DAYS,
        fits=lambda *claim: fits_one_claim(
            *claim,
            BASE_PERIOD_WAGES,
            "mt_ui_benefits_already_paid_reported",
            LONGEST_BENEFIT_YEAR_DAYS,
        ),
        is_entered=lambda person, last_year: has_input_for_period(
            person.simulation, "weeks_unemployed", last_year
        ),
    )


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
    39-51-2201(3)), so a blank start day last year doesn't change them.
    """
    return read_claims_last_year(
        person,
        period,
        parameters,
        name,
        same_claim,
        "MT",
        (
            *READ_THE_START_DAY,
            "mt_ui_benefits_already_paid",
            "mt_ui_waiting_weeks",
            "mt_ui",
        ),
        LONGEST_BENEFIT_YEAR_DAYS,
    )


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
        claim_start_dates(days, period, LONGEST_BENEFIT_YEAR_DAYS),
        np.datetime64(f"{FIRST_MODELED_YEAR}-01-01", "D"),
    )
    return read_at_dates(dates, parameters, read)
