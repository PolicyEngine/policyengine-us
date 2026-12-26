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


def countable_income_cents(spm_unit, period, parameters):
    """The unit's countable income for the year, in cents.

    The 32-bit monthly total can lose a cent, so round each person's yearly
    amount of each source to the cent and add them in 64-bit. A monthly total
    that the household enters stands.
    """
    total = "vt_ccfap_countable_income"
    if has_input_for_period(spm_unit.simulation, total, period):
        monthly = spm_unit(total, period).astype(np.float64)
        return np.rint(monthly * 100) * MONTHS_IN_YEAR
    person = spm_unit.members
    cents = np.zeros(person.count)
    for source in parameters(period).gov.states.vt.dcf.ccfap.income.sources:
        amount = person(source, period.this_year).astype(np.float64)
        cents = cents + np.rint(amount * 100)
    return spm_unit.sum(cents)


def schedule_parameters(period, parameters):
    """The program's parameters on the 15th.

    A month takes its rows, its limit and its rates from the tables in effect on
    most of its days, like its guidelines (see income/schedule.yaml). The rows and
    the limit changed on April 7 and October 6, 2024, and the infant and toddler
    rates on July 13, 2025.
    """
    middle = period.start.offset(14, "day")
    return parameters(middle).gov.states.vt.dcf.ccfap


def schedule_guidelines(spm_unit, period, parameters):
    """The yearly guidelines for the unit's column and for its own size."""
    p = parameters(period).gov.states.vt.dcf.ccfap.income.schedule
    size = spm_unit("spm_unit_size", period.this_year)
    state_group = spm_unit.household("state_group_str", period.this_year)
    year_lag = int(period.start.month < p.update_month)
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


def income_within_schedule(spm_unit, period, parameters, rate):
    """Whether income is within the schedule's last row, at this share."""
    income = countable_income_cents(spm_unit, period, parameters)
    column, own_size = schedule_guidelines(spm_unit, period, parameters)
    # Regulation II B 2 admits income up to the last row of the family's column.
    # 33 V.S.A. 3512(a)(2) also admits income up to the exact share of the
    # guideline for the family's own size, which is higher for a family of 7 or
    # more and where the printed level rounds down.
    limit = max_(printed_level_cents(column, rate), exact_level_cents(own_size, rate))
    return income <= limit


def schedule_rows(period, parameters):
    """The share of the guideline that income must exceed for each weekly share.

    The scale stores "above 175 percent" as 1.7501. It also holds rows above the
    limit in effect, which the schedule doesn't print. A family of 7 or more with
    income above the last printed row keeps that row's share.
    """
    p = schedule_parameters(period, parameters)
    scale = p.family_share.scale
    return [
        (np.round(threshold, 3), amount)
        for threshold, amount in zip(scale.thresholds, scale.amounts)
        if threshold < p.income.fpl_limit
    ]
