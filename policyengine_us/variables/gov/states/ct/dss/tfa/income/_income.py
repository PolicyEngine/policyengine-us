"""Connecticut TFA comparisons use annual cents before Core stores monthly floats."""

import numpy as np
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import in_k12_school

ANNUAL_CENTS = 1200


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def entered(entity, name, period):
    """Keep sparse inputs local when Core fills the rest of an array with zeros."""
    if not has_input_for_period(entity.simulation, name, period):
        return False
    values = entity(name, period)
    rows = entered_values(entity, name, period)
    if rows is not None:
        return np.array([row is not None for row in rows]) | (values != 0)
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


def child_in_school(person, period):
    year = period.this_year
    student = (
        in_k12_school(person, period)
        | person("is_in_secondary_school", year)
        | person("is_full_time_student", year)
    )
    child = person("ct_tfa_child", period)
    # A young parent's pay still counts if no adult lives in the unit.
    return child & student & person.spm_unit.any(~child)


def student_child(person, period):
    """CGS § 17b-80(b) disregards what a child who is a student earns."""
    # Core takes 40 for a blank age of last year. Then this year's decides.
    later = period.offset(1, "year")
    blank = reported(person, "age", later.this_year)
    blank &= ~reported(person, "age", period.this_year)
    student = child_in_school(person, period)
    if np.any(blank):
        student = np.where(blank, child_in_school(person, later), student)
    return student


def earnings(person, period, parameters):
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    total = gross(person, period, sources, "tanf_gross_earned_income")
    return np.where(student_child(person, period), 0, total)


def documented_earnings(unit, period, parameters, earned):
    """Every counted earner must have a record for this particular month."""
    person = unit.members
    name = "tanf_gross_earned_income"
    by_month = entered_values(person, name, period)
    by_year = entered_values(person, name, period.this_year)
    # Arrays don't show which months were entered, so they document nothing.
    if by_month is None or not has_input_for_period(person.simulation, name, period):
        return np.zeros(unit.count, dtype=bool)
    dated = np.array(
        [month is not None and year is None for month, year in zip(by_month, by_year)]
    )
    worker = earned != 0
    for source in parameters(period).gov.hhs.tanf.cash.income.sources.earned:
        worker |= person(source, period.this_year) != 0
    counted = worker & person("ct_tfa_member", period) & ~student_child(person, period)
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
