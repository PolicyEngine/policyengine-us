"""Weekly hours that one entry for all work leaves open in the Louisiana CCAP work test."""

from policyengine_us.model_api import *


def has_unclear_hours(person, period, parameters, required_hours):
    """Whether a business loss can hide that a person has too few paid hours.

    The model has one entry of weekly hours for all work. A person with a loss
    in one business who works less than twice the required hours in all need not
    have the required hours in either kind of work. An entry of
    la_ccap_minimum_wage_weekly_hours settles it, and a full-time student or a
    disabled person needs no hours.
    """
    year = period.this_year
    income = parameters(period).gov.states.la.ldoe.ccap.income
    has_loss = False
    for source in income.self_employment_sources:
        has_loss = has_loss | (person(source, year) < 0)
    exempt = person("is_full_time_student", year) | person("is_disabled", year)
    not_entered = person("la_ccap_minimum_wage_weekly_hours", period) < 0
    hours = person("weekly_hours_worked", year)
    return has_loss & not_entered & ~exempt & (hours < 2 * required_hours)
