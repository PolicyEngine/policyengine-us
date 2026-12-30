import numpy as np

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_us.model_api import MONTH, where
from policyengine_us.tools.part_d_lis_payment_inputs import payment_allocation
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)

# The first year of the model's SSI age limit.
FIRST_AGE_LIMIT_YEAR = 1975


def _entered_status(person, period, name="is_ssi_aged_blind_disabled"):
    """Core fills omitted people with false when a household supplies status."""
    simulation = person.simulation
    # Record the same dependency as annual_input so a later override
    # invalidates cached monthly payments. Core's input record distinguishes
    # supplied status from a cached annual calculation across branches.
    holder = simulation.get_holder(name)
    holder._record_store(period, next_sequence_number())
    if simulation._get_recorded_input_array(name, period) is None:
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
    # A yearly entry covers each month of a monthly variable.
    covers = (str(period), str(period.this_year))
    entered = []
    for row in people.values():
        value = row.get(name)
        if isinstance(value, dict):
            entered.append(
                any(str(k) in covers and v is not None for k, v in value.items())
            )
        else:
            entered.append(value is not None and str(default) in covers)
    if not any(entered):
        return True
    # Axes repeat the original population in situation order.
    return np.tile(entered, person.count // len(entered))


def _receipt_by(person, month):
    """The latest receipt that each person's household entered by this month."""
    simulation = person.simulation
    holder = simulation.get_holder("receives_ssi")
    receipt = person("receives_ssi", month)
    # Core stores false for everybody who leaves out a month that another household
    # enters. Only a false of their own ends the receipt they entered before it.
    entries = holder.get_input_periods(simulation.branch_name)
    for entry in sorted(entries, key=lambda known: known.start):
        if entry.start <= month.start:
            own = _entered_status(person, entry, "receives_ssi")
            receipt = person("receives_ssi", entry) | (receipt & np.logical_not(own))
    return receipt


def _entered_payment(person, month):
    """The SSI entered for this month, and whether it is a yearly total's share."""
    share = person.filled_array(False)
    # Only an entry counts: calculating SSI would come back to this test.
    payment = monthly_input(person, month, "ssi")
    if payment is None:
        return person.filled_array(0), share
    allocated = payment_allocation(person, month, "ssi")
    return payment, share if allocated is None else allocated


def ssi_age_attainment_month(person, period, parameters):
    """Return the attainment month, 0 for last December, or -1 if exempt."""
    year = period.this_year
    # Before the age limit's first year the entered annual status holds, so the
    # model doesn't know the month in which somebody turned 65 in 1974.
    if year.start.year < FIRST_AGE_LIMIT_YEAR:
        return np.full(person.count, -1)

    threshold = parameters(year).gov.ssa.ssi.eligibility.aged_threshold
    age = np.floor(person("age", year))
    birth_month = person("social_security_birth_month", year)
    # Under 20 CFR 416.120(c)(4), age is attained the day before the
    # birthday. Only a known first-day birthday changes the month.
    first = person("social_security_birth_day", year) == 1
    attained = birth_month - first
    tested = (
        (age == threshold)
        & (birth_month > 0)
        & (birth_month <= 12)
        & np.logical_not(_entered_status(person, year))
        & ~person("is_blind", year)
        & ~person("is_ssi_disabled", year)
        & ~person("ssi_claim_is_joint", year)
    )
    if np.any(tested):
        # Reported SSI before an age claim can be paid shows an older claim.
        december = year.first_month.offset(-1)
        # So does SSI for any month of the year before, also as a share of
        # that year's total: only a January 1 birthday can explain December's
        # by age, and that one is paid all year anyway. The person's own entry
        # of zero for a later month ends it.
        before = person.filled_array(False)
        for month in december.this_year.get_subperiods(MONTH):
            payment, _ = _entered_payment(person, month)
            stopped = (payment == 0) & _entered_status(person, month, "ssi")
            before = (payment > 0) | (before & np.logical_not(stopped))
        tested &= ~(_receipt_by(person, december) | before)
        total, most, yearly = 0, 0, False
        for month in year.get_subperiods(MONTH):
            p = parameters(month).gov.ssa.ssi
            waits = p.payment_starts_month_after_eligibility
            earlier = month.start.month < attained + waits
            payment, share = _entered_payment(person, month)
            # A share of this year's total doesn't show receipt in its month.
            paid = (payment > 0) & ~share
            tested &= ~(earlier & (person("receives_ssi", month) | paid))
            total = total + payment.astype(np.float64)
            most = most + where(earlier, 0, p.amount.individual)
            yearly = yearly | share
        # A yearly total above the most that an age claim pays shows an older one.
        tested &= ~(yearly & (np.rint(total * 100) > np.rint(most * 100)))
    return where(tested, attained, -1)


def ssi_age_reached(person, period, parameters):
    """Leave the annual test in force where no monthly adjustment applies."""
    return period.start.month >= ssi_age_attainment_month(person, period, parameters)


def ssi_payment_deferred(person, period, parameters):
    """Section 204(d) covers both SSI and federally administered supplements."""
    if period.start.year < FIRST_AGE_LIMIT_YEAR:
        return False
    if not parameters(period).gov.ssa.ssi.payment_starts_month_after_eligibility:
        return False
    return period.start.month == ssi_age_attainment_month(person, period, parameters)
