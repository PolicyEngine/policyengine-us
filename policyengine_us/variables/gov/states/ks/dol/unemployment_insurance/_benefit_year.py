import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    fits_one_claim,
    has_new_history,
    has_weeks_entered,
    is_last_years_claim,
)
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    read_last_year as read_claims_last_year,
)

# K.S.A. 44-703(d): a benefit year lasts "one full year". So one that is still running on
# January 1 began at most 366 days before.
LONGEST_BENEFIT_YEAR_DAYS = 366

# The inputs that say whether an earlier benefit year came before the claim. Either is
# enough.
EARLIER_YEAR = (
    "unemployment_insurance_has_prior_benefit_year",
    "unemployment_insurance_received_in_prior_benefit_year",
)

# The claim history ends on the day the claim was filed, as ks_ui says.
CLAIM_HISTORY = (
    *EARLIER_YEAR,
    "unemployment_insurance_insured_wages_since_prior_benefit_year",
    "unemployment_insurance_wages_since_prior_benefit_year",
)

# Inputs that stay the same for one claim. "[T]he first day of an individual's benefit
# year" sets the base period (K.S.A. 44-703(b)).
CLAIM_INPUTS = (
    "ks_ui_high_quarter_wages",
    "ks_ui_base_period_wages",
    "ks_ui_quarters_with_wages",
    *CLAIM_HISTORY,
)

# What a claim was paid before January 1, as entered.
PAID_ENTERED = "ks_ui_benefits_already_paid_reported"

# The wages left if the claim history takes some away.
WAGES_LEFT = (
    "ks_ui_high_quarter_wages_after_removal",
    "ks_ui_base_period_wages_after_removal",
    "ks_ui_quarters_with_wages_after_removal",
)

# Kansas's variables that depend on the day the benefit year began, each after the
# ones it reads.
READ_THE_START_DAY = (
    "ks_ui_weekly_benefit_amount_with_all_wages",
    "ks_ui_meets_requalifying_test",
    "ks_ui_weekly_benefit_amount",
    "ks_ui_monetarily_eligible",
    "ks_ui_weekly_payable",
    "ks_ui_maximum_benefit_amount",
)


def leaves_out_insured_wages(person, period):
    """Return whether last year's inputs leave out insured wages that this year's have.

    One claim has the same insured wages since an earlier benefit year in both years,
    because they end on the day the claim was filed. So they can't be zero last year and
    above zero this year.
    """
    wages = "unemployment_insurance_insured_wages_since_prior_benefit_year"
    return (person(wages, period) > 0) & (person(wages, period.last_year) <= 0)


def fits_last_years_inputs(person, period):
    """Return whether last year's inputs without a start day fit each claim.

    They do if the CLAIM_INPUTS are the same in both years and last year's weeks out of
    work fit into the claim (see fits_one_claim). They also do if last year has a payment
    entered in ks_ui without the wages behind it, no payment before last January 1, and
    this year's inputs give no earlier benefit year. Then no other claim can have been
    paid.
    """
    last_year = period.last_year
    had_earlier_year = person(EARLIER_YEAR[0], period) | person(EARLIER_YEAR[1], period)
    has_only_a_payment = (
        (person("ks_ui", last_year) > 0)
        & (person("ks_ui_high_quarter_wages", last_year) <= 0)
        & (person(PAID_ENTERED, last_year) <= 0)
    )
    return fits_one_claim(
        person, period, CLAIM_INPUTS, PAID_ENTERED, LONGEST_BENEFIT_YEAR_DAYS
    ) | (has_only_a_payment & ~had_earlier_year)


def is_year_entered(person, year):
    """Return whether each person's inputs give weeks out of work or a benefit.

    A zero can be a blank, as has_weeks_entered says. So only a benefit above zero
    counts.
    """
    is_entered = has_weeks_entered(person, year)
    if has_input_for_period(person.simulation, "ks_ui", year):
        is_entered = is_entered | (person("ks_ui", year) > 0)
    return is_entered


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They describe no claim if they give neither weeks out of work nor a benefit for last
    year (see is_year_entered). If last year's start day is blank, the other inputs must
    fit the claim (see fits_last_years_inputs).
    """
    return is_last_years_claim(
        person,
        period,
        LONGEST_BENEFIT_YEAR_DAYS,
        fits=fits_last_years_inputs,
        is_entered=is_year_entered,
    )


def read_last_year(person, period, parameters, name, same_claim):
    """Return last year's ``name``, right for claims that run over from last year.

    ``same_claim`` marks them. A claim keeps the limits of the day it began (K.S.A.
    44-704(c), (d) and (e)), so a blank start day last year doesn't change them. Its
    history ends on the day it was filed, so a history that is entered only for this
    year counts for last year too, with the wages it leaves. The same goes for the
    insured wages since the earlier benefit year.
    """
    return read_claims_last_year(
        person,
        period,
        parameters,
        name,
        same_claim,
        "KS",
        (
            *READ_THE_START_DAY,
            "ks_ui_benefits_already_paid",
            "ks_ui_weeks_already_paid",
            "ks_ui_waiting_weeks",
            "ks_ui",
        ),
        LONGEST_BENEFIT_YEAR_DAYS,
        (*CLAIM_HISTORY, *WAGES_LEFT),
        has_new_history(person, period, EARLIER_YEAR)
        | leaves_out_insured_wages(person, period),
    )


def shows_time_before_this_year(person, period, parameters):
    """Return whether the inputs show what happened to each claim before January 1.

    They do if the claim was paid by then, or if last year's inputs describe the
    same claim, with its weeks out of work and wages that meet the wage tests.
    """
    is_shown = person("ks_ui_benefits_already_paid", period) > 0
    same_claim = continues_last_years_claim(person, period)
    if np.any(same_claim):
        was_eligible = read_last_year(
            person, period, parameters, "ks_ui_monetarily_eligible", same_claim
        )
        has_weeks = has_weeks_entered(person, period.last_year)
        is_shown = is_shown | (same_claim & has_weeks & was_eligible)
    return is_shown
