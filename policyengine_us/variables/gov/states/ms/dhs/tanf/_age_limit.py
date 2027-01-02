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


def birthday_month(person, period, entered, *, require_underage_day=False):
    year = period.this_year
    months = person("social_security_birth_month", year).copy()
    dates = person("ss_calculator_birth_date", year)
    age = person("age", year)
    use_date = ~entered & (months == 0)
    if require_underage_day:
        use_date |= months == period.start.month
    for i in np.flatnonzero(use_date & (dates != "")):
        try:
            birth = date.fromisoformat(str(dates[i]))
        except ValueError:
            continue
        if birth.isoformat() == dates[i] and year.start.year - birth.year == age[i]:
            if months[i] == 0 or months[i] == birth.month:
                months[i] = birth.month - int(require_underage_day and birth.day == 1)
    return months


def partial_family_age(person, period, limit, entered, birth_month):
    """Preserve the old monthly fallback only within the reporting unit."""
    year = period.this_year
    missing = ~entered & (birth_month == 0) & (person("age", year) == limit)
    if not np.any(missing) or not np.any(entered):
        return np.zeros(person.count, dtype=bool)
    # Even twelve reports cannot date another person's birthday.
    # Keep the earlier grant in each month this unit reported.
    current = person.spm_unit.any(reported(person, "age_in_month", period))
    no_date = person("ss_calculator_birth_date", year) == ""
    return missing & no_date & current


def under_student_age_limit(person, period, limit):
    """The disregard ends in the birthday month (manual pp. 369, 469)."""
    age = each_age_in_month(person, period)
    entered = has_monthly_age(person, period)
    birth_month = birthday_month(person, period, entered)
    return (
        (age < limit)
        | (~entered & (age == limit) & (period.start.month < birth_month))
        | partial_family_age(person, period, limit, entered, birth_month)
    )


def is_under_age_limit(person, period, limit, *, child_support=False):
    """Whether a person is under an age limit on at least one day of the month.

    A person who reaches the limit during the year is under it through the
    birthday month unless already at the limit on its first day. The
    child support comparison counts the whole birthday month, and reads it from
    the exact date if no month is entered.
    """
    year = period.this_year
    entered = has_monthly_age(person, period)
    birth_month = birthday_month(
        person, period, entered, require_underage_day=not child_support
    )
    through_birthday = (person("age", year) < limit + 1) & (
        period.start.month <= birth_month
    )
    under = (each_age_in_month(person, period) < limit) | through_birthday
    if child_support:
        return under
    return under | partial_family_age(person, period, limit, entered, birth_month)
