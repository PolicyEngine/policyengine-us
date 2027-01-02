import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_weeks_entered,
    is_last_years_claim,
)

# SDCL § 61-1-1(3): a benefit year is a "one-year period" from the day of the claim. One
# that is still running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 366


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They need last year's start day and weeks out of work (is_last_years_claim), and the
    same result of the four-times test (SDCL § 61-6-36). The model counts pay for it up
    to the day the claim was filed (see sd_ui), so one claim has one result. If the two
    years' inputs give different ones, those of one year are wrong or leave something
    out, and last year's benefit may be on other wages than this year's.
    """
    same_claim = is_last_years_claim(
        person, period, LONGEST_BENEFIT_YEAR_DAYS, is_entered=has_weeks_entered
    )
    if not np.any(same_claim):
        return same_claim
    test = "sd_ui_meets_requalifying_test"
    return same_claim & (person(test, period) == person(test, period.last_year))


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
