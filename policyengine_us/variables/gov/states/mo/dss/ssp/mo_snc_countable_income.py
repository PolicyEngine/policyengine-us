from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import _input_keys
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class mo_snc_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Missouri SNC countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MO
    documentation = (
        "PolicyEngine approximates Supplemental Nursing Care countable income "
        "from modeled cash sources. It deducts railroad overpayment recoveries in "
        "the month the Railroad Retirement Board withholds them. Missouri DSS "
        "0610.005.00, 0610.010.00 and 0610.025.00 compare gross countable "
        "income with the monthly charge. We assume equal unemployment payments "
        "within each person's paid months. A complete calendar showing receipt "
        "controls because weeks looking for work can exceed weeks paid. With "
        "a start month, we keep reported payments and fill unknown months up "
        "to the estimated duration, wrapping from December to January. Missing "
        "weeks imply twelve months. Without a start or for survey data, we "
        "spread benefits evenly unless a complete calendar shows receipt. "
        "The model omits other "
        "Missouri-specific exclusions, overhead expenses and supported employment "
        "disregards."
    )
    reference = (
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-005-00/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-025-00/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-010-00/",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.380",
    )

    def formula(person, period, parameters):
        return annual_snc_income_cents(person, period) / (12 * 100)


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def annual_snc_income_cents(person, period):
    year = period.this_year
    income = (
        cents(person("market_income", year))
        + cents(person("social_security", year))
        + 12 * cents(person("ssi", period))
    )
    # A recovery lowers railroad income only in the month the board withholds it,
    # and never below zero.
    railroad = cents(person("railroad_benefits_excluding_lump_sums", year))
    withheld = max_(cents(person("railroad_benefits_overpayment_withheld", period)), 0)
    income = income + max_(railroad - 12 * withheld, 0)
    # A direct unemployment repayment cannot reduce other gross receipts.
    benefits = max_(cents(person("total_unemployment_compensation", year)), 0)
    simulation = person.simulation
    name = "is_receiving_unemployment_compensation"
    holder = simulation.get_holder(name)
    supplied = set(holder.get_input_periods(simulation.branch_name))
    # A vector supplied on a visible branch replaces the original rows.
    overrides = set()
    if supplied:
        overrides = {
            when
            for variable, branch, when in _input_keys(simulation)
            if variable == name and branch != "default"
        }
    months = year.get_subperiods(MONTH)
    known = np.zeros((MONTHS_IN_YEAR, person.count), dtype=bool)
    paid = np.zeros_like(known)
    for index, month in enumerate(months):
        # Always read the month so later branch inputs invalidate the result.
        flag = person(name, month)
        if month in supplied:
            # reported uses entered_values to distinguish a real False from
            # a default filled for somebody else's answer. A direct vector
            # with no original rows for this month covers everyone.
            rows = reported(person, name, month)
            known[index] = True if month in overrides or not rows.any() else rows
            paid[index] = known[index] & flag

    complete = known.all(axis=0)
    count = paid.sum(axis=0)
    current = period.start.month - 1
    received = paid[current].copy()
    if not simulation.is_over_dataset:
        start = person("unemployment_compensation_start_month", year)
        duration = person("unemployment_compensation_months", year)
        estimate = (start >= 1) & (start <= MONTHS_IN_YEAR) & (duration > 0)
        # A wholly negative calendar cannot allocate positive annual pay.
        # Preserve the start-based fallback in that case.
        unknown = ~known | (complete & (count == 0))
        # Reserve all paid months first, even when they exceed the estimate.
        people = np.arange(person.count)
        for offset in range(MONTHS_IN_YEAR):
            index = (start - 1 + offset) % MONTHS_IN_YEAR
            fill = estimate & (count < duration) & unknown[index, people]
            received |= fill & (index == current)
            count += fill
        complete = complete | estimate
    count = where(complete, count, 0)
    scheduled = where(received, benefits * 12 / max_(count, 1), 0)
    return income + where(count > 0, scheduled, benefits)


def snc_deficit_cents(person, period):
    # Avoid a float32 monthly round trip unless income itself was supplied.
    simulation = person.simulation
    holder = simulation.get_holder("mo_snc_countable_income")
    if period in holder.get_input_periods(simulation.branch_name):
        income = 12 * cents(person("mo_snc_countable_income", period))
    else:
        income = annual_snc_income_cents(person, period)

    charge = person("mo_snc_facility_base_charge", period)
    whole_cents = cents(charge)
    # Recover cent inputs exactly, but keep fractional cents from converted
    # daily contracts. Only the final deficit rounds to whole dollars.
    entered_in_cents = (whole_cents / 100).astype(charge.dtype) == charge
    charge_cents = where(entered_in_cents, whole_cents, charge.astype(np.float64) * 100)
    return (12 * charge_cents - income) / 12
