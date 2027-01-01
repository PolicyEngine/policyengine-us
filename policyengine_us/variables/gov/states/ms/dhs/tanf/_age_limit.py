from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def under_student_age_limit(person, period, limit):
    """The disregard ends in the birthday month (manual pp. 369, 469)."""
    age = each_age_in_month(person, period)
    entered = reported(person, "age_in_month", period) | reported(
        person, "monthly_age", period
    )
    birth_month = person("social_security_birth_month", period.this_year)
    return (age < limit) | (
        ~entered & (age == limit) & (period.start.month < birth_month)
    )


def is_under_age_limit(person, period, limit):
    """Whether a person is under an age limit on at least one day of the month.

    A person who reaches the limit during the year is under it through the
    month in social_security_birth_month. Without that entry, a person whose
    age is the limit is past it.
    """
    year = period.this_year
    birth_month = person("social_security_birth_month", year)
    through_birthday = (person("age", year) < limit + 1) & (
        period.start.month <= birth_month
    )
    return (each_age_in_month(person, period) < limit) | through_birthday
