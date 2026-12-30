"""Vermont's CCFAP income schedule, read to the cent.

Each row of the schedule prints the most gross income a month for a weekly
family share, in columns for families of 3 or less, 4, 5, and 6 or more. A
printed level is the row's share of the poverty guideline divided by 12 and
rounded half up to the dollar. That reproduces every level on the schedules in
effect from July 31, 2022, with one exception. For a family of 5 at 300 percent,
the printable copy of the March 22, 2026 schedule shows $9,607. The department's
web page for the same schedule shows $9,670, which is the exact amount.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def stored_cents(amount):
    """A stored yearly amount in whole cents.

    From $131,072 a 32-bit amount can stand for two or more neighboring cents.
    Take the lowest of them. Otherwise two earners whose wages add up to exactly a
    printed level could be a cent above it.
    """
    stored = amount.astype(np.float64)
    half_step = np.spacing(np.abs(amount.astype(np.float32))).astype(np.float64) / 2
    return min_(np.rint(stored * 100), np.ceil((stored - half_step) * 100))


def countable_income_cents(spm_unit, period, parameters):
    """The unit's countable income for the year, in cents.

    The 32-bit monthly total can lose a cent, so take each person's yearly amount
    of each source to the cent and add them in 64-bit. Like
    vt_ccfap_countable_income, leave out the earnings of a minor who isn't a
    primary caretaker, and take off twelve months of the child support that a
    caretaker pays this month. A monthly total that the household enters stands.
    """
    total = "vt_ccfap_countable_income"
    if has_input_for_period(spm_unit.simulation, total, period):
        monthly = spm_unit(total, period).astype(np.float64)
        return np.rint(monthly * 100) * MONTHS_IN_YEAR
    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.vt.dcf.ccfap.income
    is_caretaker = person("vt_ccfap_is_primary_caretaker", period)
    is_minor = person("age", year) < p.minor_earnings_exclusion_age
    counts_earnings = is_caretaker | ~is_minor
    cents = np.zeros(person.count)
    for source in p.sources:
        counts = counts_earnings | (source not in p.earned_sources)
        cents = cents + where(counts, stored_cents(person(source, year)), 0)
    support_paid = person("vt_ccfap_child_support_paid", period).astype(np.float64)
    support = where(is_caretaker, max_(support_paid, 0), 0)
    support_cents = np.rint(support * MONTHS_IN_YEAR * 100)
    return max_(spm_unit.sum(cents - support_cents), 0)


def month_parts(period, parameters):
    """The parts of the month with one schedule and one set of rates.

    The state can start a schedule or new rates inside a month, and it pays by the
    week. Each part is its first day and its share of the month's days.
    """
    first = period.start
    p = parameters(period).gov.states.vt.dcf.ccfap.income.schedule
    days_before = int(p.start_day) - 1
    if days_before == 0:
        return [(first, 1)]
    before = days_before / period.size_in_days
    return [(first, before), (first.offset(days_before, "day"), 1 - before)]


def month_average(values, period, parameters):
    """The average of a value for each part of the month, counted by its days."""
    parts = month_parts(period, parameters)
    return sum(weight * value for (_, weight), value in zip(parts, values))


def schedule_guidelines(spm_unit, period, parameters, day):
    """The yearly guidelines for the unit's column and for its own size."""
    p = parameters(day).gov.states.vt.dcf.ccfap.income.schedule
    size = spm_unit("spm_unit_size", period.this_year)
    state_group = spm_unit.household("state_group_str", period.this_year)
    year_lag = int((day.month, day.day) < (p.update_month, p.start_day))
    column, own_size = [
        fpg(n, state_group, period, parameters, year_lag=year_lag)
        for n in (clip(size, p.min_size, p.max_size), size)
    ]
    return column.astype(np.float64), own_size.astype(np.float64)


def printed_level_cents(guideline, rate):
    """Twelve times the printed monthly level for this share of the guideline."""
    monthly = np.floor(guideline * rate / MONTHS_IN_YEAR + 0.5)
    return monthly * MONTHS_IN_YEAR * 100


def exact_level_cents(guideline, rate):
    """This share of the yearly guideline, less any fraction of a cent."""
    return np.floor(np.round(guideline * rate * 100, 6))


def income_within_schedule(spm_unit, period, parameters, day):
    """Whether income is within the last row of the schedule in effect that day."""
    rate = parameters(day).gov.states.vt.dcf.ccfap.income.fpl_limit
    income = countable_income_cents(spm_unit, period, parameters)
    column, own_size = schedule_guidelines(spm_unit, period, parameters, day)
    # Regulation II B 2 admits income up to the last row of the family's column.
    # 33 V.S.A. 3512(a)(2) also admits income up to the exact share of the
    # guideline for the family's own size, which is higher for a family of 7 or
    # more and where the printed level rounds down.
    limit = max_(printed_level_cents(column, rate), exact_level_cents(own_size, rate))
    return income <= limit


def eligibility_entered(spm_unit, period, within):
    """Whether the household entered that the unit is eligible this month.

    The state reviews eligibility once a year (regulations III B and III D), so a
    household can enter that it qualifies with income above the last row. Core
    reads a unit without an entry as false beside a unit with one. So in a month
    that holds an entry, a unit's true value is its own. A true value also comes
    from outside the schedule if no schedule of the month admits the income, that
    is, if ``within`` is false.
    """
    entered = False
    for name in ("vt_ccfap_eligible", "vt_ccfap_income_eligible"):
        is_input = has_input_for_period(spm_unit.simulation, name, period)
        entered = entered | (spm_unit(name, period) & (is_input | ~within))
    return entered


def qualifies_in_parts(spm_unit, period, parameters):
    """Whether the unit qualifies in each part of the month.

    The state pays nothing for the days before a family qualifies. A family that is
    exempt from the income test qualifies on every day, and so does one whose
    eligibility the household enters as true.
    """
    eligible = spm_unit("vt_ccfap_eligible", period)
    parts = month_parts(period, parameters)
    if len(parts) == 1:
        return [eligible]
    within = [
        income_within_schedule(spm_unit, period, parameters, day) for day, _ in parts
    ]
    exempt = spm_unit("vt_ccfap_categorically_exempt", period)
    entered = eligibility_entered(spm_unit, period, sum(within) > 0)
    return [eligible & (is_within | exempt | entered) for is_within in within]


def schedule_rows(day, parameters):
    """The share of the guideline that income must exceed for each weekly share.

    The scale stores "above 175 percent" as 1.7501. It also holds rows above the
    limit in effect, which the schedule doesn't print. A family of 7 or more with
    income above the last printed row keeps that row's share.
    """
    p = parameters(day).gov.states.vt.dcf.ccfap
    scale = p.family_share.scale
    return [
        (np.round(threshold, 3), amount)
        for threshold, amount in zip(scale.thresholds, scale.amounts)
        if threshold < p.income.fpl_limit
    ]


def schedule_monthly_share(spm_unit, period, parameters, day):
    """The month's family share on the schedule in effect that day."""
    income = countable_income_cents(spm_unit, period, parameters)
    column, own_size = schedule_guidelines(spm_unit, period, parameters, day)
    weekly_share = own_size_share = 0
    for rate, amount in schedule_rows(day, parameters):
        above_row = income > printed_level_cents(column, rate)
        weekly_share = where(above_row, amount, weekly_share)
        above_exact_level = income > exact_level_cents(own_size, rate)
        own_size_share = where(above_exact_level, amount, own_size_share)
    # 33 V.S.A. 3512(a)(2) bars a co-payment up to a share of the guideline for
    # the family's own size (175 percent since April 1, 2024), whichever row of
    # the column the income is in.
    return where(own_size_share == 0, 0, weekly_share) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
