from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values, reported
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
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
        "income with the monthly charge. We count unemployment pay as entered "
        "when all twelve amounts reconcile with the year. Otherwise we divide it equally "
        "among each resident's paid months when the calendar is complete "
        "and shows at least one payment. Otherwise we estimate consecutive "
        "months from the start, wrapping into January, or use twelve equal "
        "shares without a start or for survey data. Outside survey data, an "
        "incomplete calendar excludes unemployment pay in care only if "
        "every month in care is explicitly unpaid. "
        "To count wages in the month received, enter monthly_employment_income "
        "for all twelve months and enter ssi separately for each month, "
        "including zeros, or enter zero SSI for the year. We use average "
        "wages with positive yearly SSI, incomplete entries or calculated SSI. "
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
    by_month = entered_pay(person, year, "monthly_employment_income")
    if by_month.any():
        # A yearly SSI entry also reports as twelve months. Only a yearly
        # zero tells us each month's SSI without separate monthly entries.
        yearly_ssi = entered_values(person, "ssi", year)
        if yearly_ssi is None:
            by_month[:] = False
        else:
            by_month &= np.array([s is None or float(s) == 0 for s in yearly_ssi])
        for month in year.get_subperiods(MONTH):
            by_month &= reported(person, "ssi", month)
        wages = 12 * cents(person("monthly_employment_income", period))
        average = cents(person("employment_income", year))
        income = income + where(by_month, wages - average, 0)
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
    visible = simulation._get_visible_branch_names()
    overrides = {
        when
        for branch, when in getattr(holder, "_ltss_set_inputs", None) or ()
        if branch in visible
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
    count = where(complete, paid.sum(axis=0), 0)
    current = period.start.month - 1
    received = paid[current]
    if not simulation.is_over_dataset:
        start = person("unemployment_compensation_start_month", year)
        duration = person("unemployment_compensation_months", year)
        estimate = (count == 0) & (start >= 1) & (start <= MONTHS_IN_YEAR)
        position = (period.start.month - start) % MONTHS_IN_YEAR
        received = where(estimate, position < duration, received)
        count = where(estimate, duration, count)

        # An unanswered or paid month in care preserves the entire estimate.
        # Twelve negative answers contradict positive annual benefits.
        unpaid = known & ~paid
        all_unpaid = ~complete & unpaid[current]
        if all_unpaid.any():
            for index, month in enumerate(months):
                arrangement = person("mo_ssp_living_arrangement", month)
                categories = arrangement.possible_values
                in_care = (arrangement != categories.SAB) & (
                    arrangement != categories.NONE
                )
                all_unpaid &= ~in_care | unpaid[index]
                if index == current:
                    all_unpaid &= in_care
            benefits = where(all_unpaid, 0, benefits)
    scheduled = where(received, benefits * 12 / max_(count, 1), 0)
    unemployment = where(count > 0, scheduled, benefits)
    monthly = entered_pay(person, year, "monthly_unemployment_compensation")
    if monthly.any():
        received_pay = 12 * cents(person("monthly_unemployment_compensation", period))
        unemployment = where(monthly, received_pay, unemployment)
    return income + unemployment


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
