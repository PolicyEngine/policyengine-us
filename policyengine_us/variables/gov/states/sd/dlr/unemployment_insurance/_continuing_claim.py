import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_weeks_entered,
    is_last_years_claim,
)

# SDCL § 61-1-1(3): a benefit year is a "one-year period" from the day of the claim. One
# that is still running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 366


def has_earlier_benefit_year(person, period):
    """Return whether either input shows a benefit year before the claim."""
    return person("unemployment_insurance_has_prior_benefit_year", period) | person(
        "unemployment_insurance_received_in_prior_benefit_year", period
    )


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They need last year's start day and weeks out of work (is_last_years_claim). If they
    leave out an earlier benefit year that this year's inputs have, they describe the
    claim as one that can't lose wages, and its benefit last year could be too high. So
    they don't count then.
    """
    same_claim = is_last_years_claim(
        person, period, LONGEST_BENEFIT_YEAR_DAYS, is_entered=has_weeks_entered
    )
    if not np.any(same_claim):
        return same_claim
    left_out = has_earlier_benefit_year(person, period) & ~has_earlier_benefit_year(
        person, period.last_year
    )
    return same_claim & ~left_out


def had_payable_week_last_year(person, period, waiting_weeks):
    """Return whether last year's inputs show that each claim's waiting week was served.

    They do if they describe the same claim with a week out of work for which it could
    be paid.
    """
    same_claim = continues_last_years_claim(person, period)
    if not np.any(same_claim):
        return same_claim
    last_year = period.last_year
    return (
        same_claim
        & (person("sd_ui_weekly_payable", last_year) > 0)
        & (person("weeks_unemployed", last_year) >= waiting_weeks)
    )
