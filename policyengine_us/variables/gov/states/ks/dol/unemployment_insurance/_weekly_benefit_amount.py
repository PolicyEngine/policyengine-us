import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)


def weekly_benefit_amount(high_quarter_wages, person, period, parameters):
    """Kansas's weekly benefit amount for one highest quarter's wages.

    The minimum and maximum are those in force when the claimant's benefit year
    began. They stay the same for that whole year (K.S.A. 44-704(c), (d) and (e)).
    """
    # Recover whole cents first. In single precision, 4.25% of $6,376.47, or
    # $270.999975, becomes $271.
    high_quarter_cents = np.round(high_quarter_wages.astype(np.float64) * 100)

    def amount_on(q):
        p = q.gov.states.ks.dol.unemployment_insurance.wba
        # The rate has four decimals, so rounding to six drops only float error.
        uncapped_amount = np.round(high_quarter_cents * p.rate, 6) / 100
        # K.S.A. 44-704(b): apply the bounds, then drop any fractional dollar.
        return np.floor(np.clip(uncapped_amount, p.min, p.max))

    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.size(days) == 0:
        return amount_on(parameters(period))
    # A negative day counts back from the period's first day. A benefit year lasts
    # one full year (44-703(d)), so one still running began at most 366 days before.
    days_back = np.clip(np.asarray(days), -366, 0).astype("timedelta64[D]")
    start_dates = benefit_year_start_dates(days, period) + days_back
    # Parameters have no values before the first modeled year. An earlier start reads
    # the earliest amounts.
    start_dates = np.maximum(start_dates, np.datetime64(f"{FIRST_MODELED_YEAR}-01-01"))
    return read_at_dates(start_dates, parameters, amount_on)
