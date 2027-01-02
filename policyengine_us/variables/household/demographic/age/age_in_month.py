from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class age_in_month(Variable):
    value_type = float
    entity = Person
    label = "Age in the month"
    documentation = (
        "Use this person's entered monthly age, including zero, or their yearly "
        "age if missing. When nobody enters an age for a month, monthly_age "
        "uses yearly ages. When someone does, monthly_age shows zero for "
        "missing entries. For a year, age_in_month sums the twelve monthly ages."
    )
    unit = "year"
    definition_period = MONTH

    def formula(person, period, parameters):
        return calculated_age_in_month(person, period)


def calculated_age_in_month(person, period):
    monthly_age = person("monthly_age", period)
    # The marker tells a newborn's entered 0 from a missing monthly age.
    entered = person("medicaid_ltss_monthly_age_explicit_marker", period)
    yearly_age = person("age", period.this_year)
    return where((monthly_age > 0) | entered, monthly_age, yearly_age)


def each_age_in_month(person, period):
    """Each person's entered age_in_month, zero included, or the calculated one.

    When one person has an entry, Core gives the others zero and skips the
    formula.
    """
    age = person("age_in_month", period)
    entered = reported(person, "age_in_month", period)
    if entered.all() or not entered.any():
        return age
    return where(entered | (age > 0), age, calculated_age_in_month(person, period))
