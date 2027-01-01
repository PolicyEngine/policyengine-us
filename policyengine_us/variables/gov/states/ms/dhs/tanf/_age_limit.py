from datetime import date

import numpy as np

from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def has_monthly_age(person, period):
    return reported(person, "age_in_month", period) | reported(
        person, "monthly_age", period
    )


def birthday_month(person, period, entered):
    year = period.this_year
    months = person("social_security_birth_month", year).copy()
    dates = person("ss_calculator_birth_date", year)
    age = person("age", year)
    for i in np.flatnonzero(~entered & (months == 0) & (dates != "")):
        try:
            birth = date.fromisoformat(str(dates[i]))
        except ValueError:
            continue
        if birth.isoformat() == dates[i] and year.start.year - birth.year == age[i]:
            months[i] = birth.month
    return months


def under_student_age_limit(person, period, limit):
    """The disregard ends in the birthday month (manual pp. 369, 469)."""
    age = each_age_in_month(person, period)
    entered = has_monthly_age(person, period)
    birth_month = birthday_month(person, period, entered)
    return (age < limit) | (
        ~entered & (age == limit) & (period.start.month < birth_month)
    )


def is_under_age_limit(person, period, limit):
    """Whether a person is under an age limit on at least one day of the month.

    A person who reaches the limit during the year is under it through the
    birthday month. Without a month or matching date, the limit has passed.
    """
    year = period.this_year
    birth_month = birthday_month(person, period, has_monthly_age(person, period))
    through_birthday = (person("age", year) < limit + 1) & (
        period.start.month <= birth_month
    )
    return (each_age_in_month(person, period) < limit) | through_birthday
