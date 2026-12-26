from policyengine_us.variables.gov.states._ui_continuing_claims import (
    is_last_years_claim,
)

# K.S.A. 44-703(d): a benefit year lasts "one full year". So one that is still running on
# January 1 began at most 366 days before.
LONGEST_BENEFIT_YEAR_DAYS = 366


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it."""
    return is_last_years_claim(person, period, LONGEST_BENEFIT_YEAR_DAYS)
