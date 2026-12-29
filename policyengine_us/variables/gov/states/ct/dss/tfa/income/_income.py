"""Connecticut TFA comparisons use annual cents before Core stores monthly floats."""

import numpy as np
from policyengine_us.tools.general import has_input_for_period

ANNUAL_CENTS = 1200


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def entered(entity, name, period, *, named_month=False):
    """Keep sparse inputs local when Core fills the rest of an array with zeros."""
    sim = entity.simulation
    if not has_input_for_period(sim, name, period):
        return False
    values = entity(name, period)
    rows = (getattr(sim, "situation_input", None) or {}).get(entity.entity.plural, {})
    if rows:

        def supplied(row):
            value = row.get(name)
            if isinstance(value, dict):
                return str(period) in value
            return not named_month and value is not None

        explicit = np.array([supplied(row) for row in rows.values()])
        if explicit.size == values.size:
            return explicit if named_month else explicit | (values != 0)
    if named_month:
        # Array-only simulations lose the submitted dates. A yearly input
        # alone fills all twelve months equally for that person. Treat such
        # a series as undated, even if another row has gaps or different pay.
        nonzero = values != 0
        varied = np.zeros(values.size, dtype=bool)
        for month in period.this_year.get_subperiods("month"):
            if not has_input_for_period(sim, name, month):
                return nonzero
            varied |= entity(name, month) != values
        return nonzero & varied
    # Array-only inputs do not distinguish omitted rows from explicit zero.
    return (values != 0) | (values.size == 1)


def gross(person, period, sources, name):
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total += cents(person(source, period.this_year))
    override = entered(person, name, period)
    if override is not False:
        total = np.where(override, cents(person(name, period)) * 12, total)
    return np.where(person("ct_tfa_member", period), total, 0)


def earnings(person, period, parameters):
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    return gross(person, period, sources, "tanf_gross_earned_income")


def documented_earnings(unit, period, parameters, earned):
    """Every counted earner must have a record for this particular month."""
    person = unit.members
    dated = entered(person, "tanf_gross_earned_income", period, named_month=True)
    if dated is False:
        return np.zeros(unit.count, dtype=bool)
    worker = earned != 0
    for source in parameters(period).gov.hhs.tanf.cash.income.sources.earned:
        worker |= person(source, period.this_year) != 0
    counted = worker & person("ct_tfa_member", period)
    return unit.any(counted & dated) & ~unit.any(counted & ~dated)


def applicant_earnings(person, period, parameters):
    p = parameters(period).gov.states.ct.dss.tfa.income.deduction.new_applicant
    return np.maximum(earnings(person, period, parameters) - p.amount * ANNUAL_CENTS, 0)


def unearned(unit, period, parameters):
    person = unit.members
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    total = unit.sum(gross(person, period, sources, "tanf_gross_unearned_income"))
    support = cents(person("child_support_received", period.this_year))
    included = unit.sum(support * person("ct_tfa_member", period))
    p = parameters(period).gov.states.ct.dss.tfa.income.deduction
    return np.maximum(0, total - np.minimum(included, p.child_support * ANNUAL_CENTS))


def countable_unearned(unit, period, parameters):
    name = "ct_tfa_countable_unearned_income"
    override = entered(unit, name, period)
    calculated = unearned(unit, period, parameters)
    if override is False:
        return calculated
    return np.where(override, cents(unit(name, period)) * 12, calculated)


def application(unit, period, parameters):
    person = unit.members
    earned = applicant_earnings(person, period, parameters)
    name = "ct_tfa_countable_earned_income_at_application"
    override = entered(person, name, period)
    if override is not False:
        direct = cents(person(name, period)) * 12
        earned = np.where(override, direct * person("ct_tfa_member", period), earned)
    return unit.sum(earned) + countable_unearned(unit, period, parameters)


def guideline(unit, period):
    # Before chart rounding the guideline is an integral annual dollar amount.
    return np.rint(unit("ct_tfa_fpg", period).astype(np.float64) * ANNUAL_CENTS)


def threshold(fpg, rate, rounded):
    line = np.rint(fpg * rate)
    return np.ceil(line / ANNUAL_CENTS) * ANNUAL_CENTS if rounded else line
