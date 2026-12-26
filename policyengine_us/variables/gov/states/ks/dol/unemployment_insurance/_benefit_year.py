import numpy as np

from policyengine_us.variables.gov.states._ui_continuing_claims import (
    is_last_years_claim,
)

# K.S.A. 44-703(d): a benefit year lasts "one full year". So one that is still running on
# January 1 began at most 366 days before.
LONGEST_BENEFIT_YEAR_DAYS = 366


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it."""
    return is_last_years_claim(person, period, LONGEST_BENEFIT_YEAR_DAYS)


def shows_time_before_this_year(person, period):
    """Return whether the inputs show what happened to each claim before January 1.

    They do if the claim was paid by then, or if last year's inputs describe the
    same claim, with wages that meet the wage tests.
    """
    is_shown = person("ks_ui_benefits_already_paid", period) > 0
    same_claim = continues_last_years_claim(person, period)
    if np.any(same_claim):
        was_eligible = person("ks_ui_monetarily_eligible", period.last_year)
        is_shown = is_shown | (same_claim & was_eligible)
    return is_shown
