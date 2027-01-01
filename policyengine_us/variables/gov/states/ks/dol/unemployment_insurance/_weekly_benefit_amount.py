import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    claim_start_dates,
)
from policyengine_us.variables.gov.states._ui_wages_left import infer_wages_left
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    LONGEST_BENEFIT_YEAR_DAYS,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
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
    start_dates = claim_start_dates(days, period, LONGEST_BENEFIT_YEAR_DAYS)
    # Parameters have no values before the first modeled year. An earlier start reads
    # the earliest amounts.
    start_dates = np.maximum(start_dates, np.datetime64(f"{FIRST_MODELED_YEAR}-01-01"))
    return read_at_dates(start_dates, parameters, amount_on)


def wages_left(person, period, parameters):
    """The total, the highest quarter and the number of quarters left (infer_wages_left)."""

    def gives_the_maximum(high_quarter_wages):
        def amount(wages):
            return weekly_benefit_amount(wages, person, period, parameters)

        return amount(high_quarter_wages) == amount(
            np.full_like(high_quarter_wages, 1e9)
        )

    return infer_wages_left(
        claim_wages(person),
        period,
        "ks_ui_base_period_wages",
        "ks_ui_high_quarter_wages",
        "ks_ui_quarters_with_wages",
        gives_the_most=gives_the_maximum,
    )
