import numpy as np

from policyengine_us.model_api import where
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


def _entered_status(person, year):
    """Core fills omitted people with false when a household supplies status."""
    name = "is_ssi_aged_blind_disabled"
    if annual_input(person, year, name) is None:
        return False
    people = (person.simulation.situation_input or {}).get("people", {})
    if not people:
        return True  # A directly supplied vector covers the population.
    entered = np.array(
        [str(year) in people.get(pid, {}).get(name, {}) for pid in person.ids]
    )
    return entered if entered.any() else True


def ssi_abd_status(person, year):
    status = person("is_ssi_aged_blind_disabled", year)
    entered = _entered_status(person, year)
    if np.isscalar(entered):
        return status
    calculated = (
        person("is_ssi_aged", year)
        | person("is_blind", year)
        | person("is_ssi_disabled", year)
    )
    return where(entered, status, calculated)


def ssi_age_attainment_month(person, period, parameters):
    """Return the attainment month, 0 for last December, or -1 if exempt."""
    year = period.this_year

    threshold = parameters(year).gov.ssa.ssi.eligibility.aged_threshold
    age = np.floor(person("age", year))
    birth_month = person("social_security_birth_month", year)
    # Under 20 CFR 416.120(c)(4), age is attained the day before the
    # birthday. Only a known first-day birthday changes the month.
    first = person("social_security_birth_day", year) == 1
    tested = (
        (age == threshold)
        & (birth_month > 0)
        & (birth_month <= 12)
        & np.logical_not(_entered_status(person, year))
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
