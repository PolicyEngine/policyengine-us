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
    return (person("age_in_month", period) < limit) | through_birthday
