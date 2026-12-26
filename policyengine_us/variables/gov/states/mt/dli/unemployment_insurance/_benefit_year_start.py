import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_benefit_year_start,
    read_at_dates,
)

# MCA 39-51-201(3): a benefit year has 52 weeks, or 53 if a new claim would
# otherwise share a quarter with the old one's base period. So one that is still
# running on January 1 began at most this many days before.
LONGEST_BENEFIT_YEAR_DAYS = 53 * 7


def read_at_claim_start(person, period, parameters, read):
    """Return each person's ``read`` of the parameters on their claim's first day.

    It is read_at_benefit_year_start, plus claims that continue from the year
    before: a negative day counts back from the period's first day, so -208 in
    2027 is June 7, 2026. No date is before the first year the model computes,
    where Montana's amounts have no value. ``read`` follows the contract of
    read_at_dates.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if not np.any(days < 0):
        return read_at_benefit_year_start(person, period, parameters, read)
    # This checks the days, and gives the period's first day for a negative one.
    dates = benefit_year_start_dates(days, period)
    days_back = np.clip(np.asarray(days), -LONGEST_BENEFIT_YEAR_DAYS, 0)
    dates = np.maximum(
        dates + days_back.astype("timedelta64[D]"),
        np.datetime64(f"{FIRST_MODELED_YEAR}-01-01", "D"),
    )
    return read_at_dates(dates, parameters, read)
