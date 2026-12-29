from policyengine_us.model_api import max_, min_, np
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry


def _whole_monthly_dollars(amount):
    # Recover annual cents before flooring the monthly amount (HAR 17-676-50).
    return np.floor(np.round(amount * 1_200) / 1_200)


def whole_dollar_income(person, period, parameters, kind, transferred=0):
    """A person's monthly TANF income with each source rounded down."""
    name = f"tanf_gross_{kind}_income"
    total = person(name, period).astype(np.float64)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    # Before July 2010 only the total is available.
    if not getattr(sources, kind, None):
        return _whole_monthly_dollars(total)

    entered = has_entry(person, name, period)
    # Core divides annual totals across months, including fractions of a cent.
    # Only a dated monthly entry is in monthly cents before annualization.
    total_cents = np.rint(total * 1_200)
    if entered.any():
        situation = getattr(person.simulation, "situation_input", None) or {}
        monthly = [
            isinstance(row.get(name), dict) and row[name].get(str(period)) is not None
            for row in situation.get("people", {}).values()
        ]
        if any(monthly) and person.count % len(monthly) == 0:
            total_cents = np.where(
                np.tile(monthly, person.count // len(monthly)),
                np.rint(total * 100) * 12,
                total_cents,
            )
    source_cents = np.zeros_like(total)
    whole_sources = np.zeros_like(total)
    for source in getattr(sources, kind):
        annual = person(source, period.this_year).astype(np.float64)
        cents = np.rint(annual * 100)
        # Compare the intact sources before excluding assigned support.
        source_cents += cents
        if source == "child_support_received":
            monthly_cents = np.rint(transferred * 100)
            cents -= np.clip(monthly_cents * 12, 0, max_(cents, 0))
        whole_sources += np.floor(cents / 1_200)
    return np.where(
        entered & (total_cents != source_cents),
        np.floor(total_cents / 1_200),
        whole_sources,
    )


def after_earned_income_disregard(gross, deductions, rate):
    """Earnings after 20%, $200 and the disregard, each a whole dollar."""
    gross = gross.astype(np.float64)
    standard = np.floor(np.round(gross * deductions.standard_rate, 8))
    remainder = max_(gross - standard - deductions.flat_amount, 0)
    disregard = np.floor(np.round(remainder * rate, 8))
    return remainder - disregard


def standard_of_need(size, p):
    """Monthly need for each unit size, rounded down after adding the
    yearly amount for every person above the table."""
    size = max_(size, 1).astype(int)
    table_size = min_(size, int(p.table_size))
    additional = size - table_size
    monthly = p.amount[table_size] + additional * p.additional_person / 12
    return np.floor(np.round(monthly, 2))


def full_standard_of_assistance(need, p):
    return np.floor(np.round(need * p.rate, 2))
