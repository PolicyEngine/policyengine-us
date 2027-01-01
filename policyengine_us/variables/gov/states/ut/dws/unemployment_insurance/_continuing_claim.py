import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_new_history,
    has_weeks_entered,
    is_last_years_claim,
)

# Utah Code § 35A-4-201(2): a benefit year has 52 weeks. One that is still running on
# January 1 began less than this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 52 * 7


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They need last year's start day and weeks out of work (is_last_years_claim). If they
    leave out an earlier paid benefit year that this year's inputs have, they describe
    the claim as a first one, which needs no pay since. Its benefit last year could then
    be one that the claimant didn't get. So they don't count.
    """
    same_claim = is_last_years_claim(
        person, period, LONGEST_BENEFIT_YEAR_DAYS, is_entered=has_weeks_entered
    )
    if not np.any(same_claim):
        return same_claim
    return same_claim & ~has_new_history(person, period)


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
        & (person("ut_ui_weekly_payable", last_year) > 0)
        & (person("weeks_unemployed", last_year) >= waiting_weeks)
    )
