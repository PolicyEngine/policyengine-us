from datetime import date

import numpy as np

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import period as to_period
from policyengine_us.model_api import MONTH, YEAR, where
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

    def covers(key):
        # A yearly entry covers each month of a monthly variable. Core accepts more than
        # one spelling of a month, and reads the first day of a month as that month.
        known = to_period(str(key))
        return known == period.this_year or (
            known.unit != YEAR and known.start == period.start
        )

    entered = []
    for row in people.values():
        value = row.get(name)
        entries = value if isinstance(value, dict) else {default: value}
        entered.append(
            any(
                covers(k) for k, v in entries.items() if k is not None and v is not None
            )
        )
    if not any(entered):
        return True
    # Axes repeat the original population in situation order.
    return np.tile(entered, person.count // len(entered))


def _received_by(person, month):
    """Whether each person's last entry by this month, payment or report, is SSI."""
    simulation = person.simulation
    received = person.filled_array(False)
    # A report comes after the payment for its month, which can be a share of a yearly
    # total. The month itself is always checked, so that Core notices a later entry.
    entries = [
        (entry.start, name == "receives_ssi", name, entry)
        for name in ("ssi", "receives_ssi")
        for entry in {
            month,
            *simulation.get_holder(name).get_input_periods(simulation.branch_name),
        }
        if entry.start <= month.start and entry.size == 1
    ]
    for _, _, name, entry in sorted(entries):
        # Core stores zero or false for everybody who leaves out a month that another
        # household enters. Only an entry of their own changes the answer.
        own = _entered_status(person, entry, name)
        if np.any(own):
            received = where(own, person(name, entry) > 0, received)
    return received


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
    birth_day = person("social_security_birth_day", year)
    first = birth_day == 1
    exact = person("ss_calculator_birth_date", year)
    missing = (age == threshold) & (birth_day == 0) & (exact != "")
    # Before the waiting month, SSI prorated the first payment. The model
    # pays a full month then, so do not add a full check for just one day.
    if (
        np.any(missing)
        and parameters(period).gov.ssa.ssi.payment_starts_month_after_eligibility
    ):
        birth_month = birth_month.copy()
        for i in np.flatnonzero(missing):
            try:
                birthday = date.fromisoformat(str(exact[i]))
            except ValueError:
                continue
            # A date counts only if its year and month agree with the age and
            # birth month entered. A date that shows an earlier 65th birthday
            # means the person was 65 all year.
            reached = birthday.year + threshold
            if reached < year.start.year:
                birth_month[i] = 0
            elif reached == year.start.year and birth_month[i] in (0, birthday.month):
                birth_month[i] = birthday.month
                first[i] = birthday.day == 1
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
        # So does SSI in the last entry before this year, also as a share of a yearly
        # total: only a January 1 birthday can explain it by age, and that one is paid
        # all year anyway.
        tested &= ~_received_by(person, year.first_month.offset(-1))
        total, most, yearly = 0, 0, False
        for month in year.get_subperiods(MONTH):
            p = parameters(month).gov.ssa.ssi
            waits = p.payment_starts_month_after_eligibility
            earlier = month.start.month < attained + waits
            payment, share = _entered_payment(person, month)
            payment = payment.astype(np.float64)
            # A share of this year's total doesn't show receipt in its month.
            paid = (payment > 0) & ~share
            tested &= ~(earlier & (person("receives_ssi", month) | paid))
            total = total + payment
            # A share can be up to the full rate. A payment for the month is known.
            known = where(share, p.amount.individual, payment)
            most = most + where(earlier, 0, known)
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
