from policyengine_us.model_api import *


def weekly_care_hours(person, year):
    # A weekly input in another household can suppress the calculated hours.
    return max_(
        person("childcare_hours_per_week", year),
        person("childcare_days_per_week", year)
        * person("childcare_hours_per_day", year),
    )


def nc_scca_level_of_care(person, period, parameters):
    """The share of the full-time market rate for the child's weekly hours.

    Chapter 5, PDF p. 23, and chapter 16, PDF p. 3. No entry replaces it, so
    one family's answer can't change the level of another family's child.
    """
    if period.start >= (2026, 5, 1):
        p = parameters(period).gov.states.nc.ncdhhs.scca
        year = period.this_year
        hours = weekly_care_hours(person, year)
        school_age = person("nc_scca_is_school_age", year)
        # Fractional hours above each upper limit enter the next band.
        return where(
            (hours > 0) & ~school_age, p.level_of_care.calc(hours, right=True), 1
        )
    return np.ones(person.count)
