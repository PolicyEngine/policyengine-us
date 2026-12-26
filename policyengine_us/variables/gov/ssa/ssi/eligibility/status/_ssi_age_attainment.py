import numpy as np

from policyengine_us.model_api import where
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


def ssi_age_attainment_month(person, period, parameters):
    """Return the attainment month, 0 for last December, or -1 if exempt."""
    year = period.this_year
    if annual_input(person, year, "is_ssi_aged_blind_disabled") is not None:
        return -1

    threshold = parameters(year).gov.ssa.ssi.eligibility.aged_threshold
    age = np.floor(person("age", year))
    birth_month = person("social_security_birth_month", year)
    # Under 20 CFR 416.120(c)(4), age is attained the day before the
    # birthday. Only a known first-day birthday changes the month.
    first = person("social_security_birth_day", year) == 1
    tested = (
        (age == threshold)
        & (birth_month > 0)
        & ~person("is_blind", year)
        & ~person("is_ssi_disabled", year)
        & ~person("ssi_claim_is_joint", year)
    )
    return where(tested, birth_month - first, -1)


def ssi_age_reached(person, period, parameters):
    """Leave the annual test in force where no monthly adjustment applies."""
    return period.start.month >= ssi_age_attainment_month(person, period, parameters)


def ssi_payment_deferred(person, period, parameters):
    """Section 204(d) covers both SSI and federally administered supplements."""
    if not parameters(period).gov.ssa.ssi.payment_starts_month_after_eligibility:
        return False
    return period.start.month == ssi_age_attainment_month(person, period, parameters)
