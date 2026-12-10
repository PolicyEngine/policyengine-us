from policyengine_us.model_api import *


class unemployment_insurance_benefit_year_start_day(Variable):
    value_type = int
    entity = Person
    label = "Unemployment insurance benefit year start day of the year"
    documentation = (
        "Day of the modeled year on which the claimant's regular state "
        "unemployment insurance benefit year begins, counting January 1 as "
        "day 1; most states start it on the Sunday of the week the claim is "
        "filed. A direct input that PolicyEngine cannot derive from annual "
        "data. State models that use it read the amounts their law fixes for "
        "a whole benefit year, such as the minimum and maximum weekly benefit, "
        "on this day. Zero, the default, reads January 1, the same amounts an "
        "annual period reads without it. A day before 1 reads January 1 and a "
        "day after the end of the year reads December 31. It cannot express a "
        "benefit year that began in an earlier year, which reads January 1."
    )
    unit = "day"
    definition_period = YEAR
    default_value = 0


def benefit_year_start_dates(days, period):
    """Return the calendar date of each benefit-year start day in a period."""
    first = np.datetime64(period.start.date, "D")
    last = np.datetime64(period.stop.date, "D")
    last_offset = (last - first).astype(int)
    offsets = clip(np.asarray(days) - 1, 0, last_offset)
    return first + offsets.astype("timedelta64[D]")


def read_at_dates(dates, parameters, read):
    """Read a value at each date, looking each distinct date up once.

    ``read`` receives the parameter tree at one date and returns a scalar or
    an array with one value per person.
    """
    values = np.zeros(len(dates))
    for date in np.unique(dates):
        values = where(dates == date, read(parameters(str(date))), values)
    return values


def read_at_benefit_year_start(person, period, parameters, read):
    """Read a value at each person's benefit-year start.

    Use it only for amounts the law fixes for a whole benefit year. Amounts
    that change for every week paid, whatever the benefit year, need a weekly
    reading instead.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    dates = benefit_year_start_dates(days, period)
    return read_at_dates(dates, parameters, read)
