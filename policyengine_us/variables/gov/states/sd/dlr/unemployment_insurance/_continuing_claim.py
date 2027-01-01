import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_new_history,
    has_weeks_entered,
    is_last_years_claim,
)

# SDCL § 61-1-1(3): a benefit year is a "one-year period" from the day of the claim. One
# that is still running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 366

# Either input shows an earlier benefit year.
HISTORY = (
    "unemployment_insurance_has_prior_benefit_year",
    "unemployment_insurance_received_in_prior_benefit_year",
)


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They need last year's start day and weeks out of work (is_last_years_claim).
    """
    return is_last_years_claim(
        person, period, LONGEST_BENEFIT_YEAR_DAYS, is_entered=has_weeks_entered
    )


def had_payable_week_last_year(person, period, waiting_weeks):
    """Return whether last year's inputs show that each claim's waiting week was served.

    They do if they describe the same claim with a week out of work for which it could
    be paid. If they leave out an earlier benefit year that this year's inputs have,
    they don't show whether the claimant met the four-times test by then.
    """
    same_claim = continues_last_years_claim(person, period)
    if not np.any(same_claim):
        return same_claim
    last_year = period.last_year
    return (
        same_claim
        & (person("sd_ui_weekly_payable", last_year) > 0)
        & (person("weeks_unemployed", last_year) >= waiting_weeks)
        & ~has_new_history(person, period, HISTORY)
    )
