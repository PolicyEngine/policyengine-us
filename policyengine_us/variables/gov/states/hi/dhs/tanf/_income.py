from policyengine_us.model_api import add, max_, min_, np


def _whole_monthly_dollars(amount):
    # Recover annual cents before flooring the monthly amount (HAR 17-676-50).
    return np.floor(np.round(amount * 1_200) / 1_200)


def whole_dollar_income(person, period, parameters, kind):
    """A person's monthly TANF income with each source rounded down."""
    name = f"tanf_gross_{kind}_income"
    total = person(name, period).astype(np.float64)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    # Before July 2010 only the total is available.
    simulation = person.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if not getattr(sources, kind, None):
        return _whole_monthly_dollars(total)
    if period in inputs or period.this_year in inputs:
        # Sparse situations may enter the total for just one person.
        people = (simulation.situation_input or {}).get("people", {})
        entries = [
            str(period) in row.get(name, {})
            or str(period.this_year) in row.get(name, {})
            for row in people.values()
        ]
        if not any(entries) or all(entries):
            return _whole_monthly_dollars(total)
        entered = np.resize(entries, total.shape)
    else:
        entered = False
    whole_sources = np.zeros_like(total)
    for source in getattr(sources, kind):
        amount = add(person, period, [source]).astype(np.float64)
        whole_sources += _whole_monthly_dollars(amount)
    # A separately entered total supersedes its components.
    return np.where(
        entered,
        _whole_monthly_dollars(total),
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
