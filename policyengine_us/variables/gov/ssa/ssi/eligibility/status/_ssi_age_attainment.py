import numpy as np

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders.helpers import get_stored_input
from policyengine_us.model_api import where


def _entered_status(person, year):
    """Core fills omitted people with false when a household supplies status."""
    simulation = person.simulation
    # Record the same dependency as annual_input so a later override
    # invalidates cached monthly payments. Only the nearest visible store
    # can supply the status, and a calculated annual value is not an input.
    holder = simulation.get_holder("is_ssi_aged_blind_disabled")
    holder._record_store(year, next_sequence_number())
    stored = holder.get_known_branch_periods()
    for branch in simulation._get_visible_branch_names():
        if (branch, year) in stored:
            if get_stored_input(holder, year, branch) is None:
                return False
            break
    else:
        return False
    # The YAML builder retains the original rows and their default period
    # separately. Direct simulations normally have explicit period keys.
    situation = getattr(simulation, "_ltss_builder_input", None) or getattr(
        simulation, "situation_input", None
    )
    people = (situation or {}).get("people", {})
    if not people:
        return True  # A directly supplied vector covers the population.
    default = getattr(simulation, "_ltss_builder_default_period", None)
    entered = []
    for row in people.values():
        value = row.get("is_ssi_aged_blind_disabled")
        if isinstance(value, dict):
            entered.append(
                any(str(k) == str(year) and v is not None for k, v in value.items())
            )
        else:
            entered.append(value is not None and str(default) == str(year))
    if not any(entered):
        return True
    # Axes repeat the original population in situation order.
    return np.tile(entered, person.count // len(entered))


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
