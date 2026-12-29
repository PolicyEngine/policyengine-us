from policyengine_us.model_api import *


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
        "the month the Railroad Retirement Board withholds them. It allocates "
        "annual unemployment benefits among reported receipt months only when all "
        "twelve months are supplied and at least one indicates receipt. "
        "Otherwise, for households with a reported start month, it divides "
        "benefits equally over unemployment_compensation_months starting then "
        "and wrapping from December to January within the year. Missing weeks "
        "mean twelve months. Without a start month or for datasets, it spreads "
        "benefits evenly across the year. It omits other "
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
        + 12 * cents(person("ssi_before_combined_limit", period))
    )
    # A recovery lowers railroad income only in the month the board withholds it,
    # and never below zero.
    railroad = cents(person("railroad_benefits_excluding_lump_sums", year))
    withheld = max_(cents(person("railroad_benefits_overpayment_withheld", period)), 0)
    income = income + max_(railroad - 12 * withheld, 0)
    # A direct unemployment repayment cannot reduce other gross receipts.
    benefits = max_(cents(person("total_unemployment_compensation", year)), 0)
    simulation = person.simulation
    holder = simulation.get_holder("is_receiving_unemployment_compensation")
    count = np.zeros_like(income)
    received = np.zeros_like(income, dtype=bool)
    supplied = set(holder.get_input_periods(simulation.branch_name))
    # Read every month so a later branch input invalidates the cached
    # annual fallback. Inferred receipt months are not reported payments.
    months = year.get_subperiods(MONTH)
    complete = supplied.issuperset(months)
    for month in months:
        flag = person("is_receiving_unemployment_compensation", month)
        if complete:
            count += flag
            if month == period:
                received = flag
    # A month supplied for another household can store False for this person.
    # Derive the fallback independently of those shared monthly inputs.
    if not simulation.is_over_dataset:
        start = person("unemployment_compensation_start_month", year)
        duration = person("unemployment_compensation_months", year)
        use_calendar = (count == 0) & (start >= 1) & (start <= MONTHS_IN_YEAR)
        position = (period.start.month - start) % MONTHS_IN_YEAR
        received = where(use_calendar, position < duration, received)
        count = where(use_calendar, duration, count)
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
