import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    claim_start_dates,
    is_last_years_claim,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
    read_at_dates,
)

# MCA 39-51-201(3): a benefit year has 52 weeks, or 53 if a new claim would
# otherwise share a quarter with the old one's base period. So one that is still
# running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 53 * 7


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    MCA 39-51-201(3): "A subsequent benefit year may not be established in Montana
    until the expiration of the current benefit year". So start days less than 52
    weeks apart belong to one claim. A blank day last year reads as January 1. No
    claim carries over from before the first year the model computes.
    """
    return is_last_years_claim(person, period, LONGEST_BENEFIT_YEAR_DAYS)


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
