from policyengine_us.model_api import *


class unemployment_insurance_benefit_year_start_day(Variable):
    value_type = int
    entity = Person
    label = "Unemployment insurance benefit year start day of the year"
    documentation = (
        "Day of the modeled period on which the claimant's regular state "
        "unemployment insurance benefit year begins, counting the period's "
        "first day (January 1 for a calendar year) as day 1; most states "
        "start it on the Sunday of the week the claim takes effect. A direct "
        "input that PolicyEngine cannot derive from annual data. State models "
        "that use it read the amounts their law fixes for a whole benefit "
        "year, such as the minimum and maximum weekly benefit, on this day. "
        "Zero, the default, reads the period's first day, the same amounts an "
        "annual period reads without it. A day before 1 reads the first day "
        "and a day after the end of the period reads its last day. It cannot "
        "express a benefit year that began in an earlier period, which reads "
        "the period's first day. A value set for one year does not carry over "
        "to later years. It is the benefit year's start, not the day the claim "
        "was filed or determined; a rule the law keys to one of those days "
        "needs its own input."
    )
    unit = "day"
    definition_period = YEAR
    default_value = 0

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook: a benefit
        # year that began on day 187 of 2025 says nothing about 2026.
        return simulation.calculate(variable_name, period)


def benefit_year_start_dates(days, period):
    """Return the calendar date of each day-of-period number in a period.

    Day 1 is the period's first day. Days below 1 give the first day and days
    past the end give the last day. It serves any day-of-period input, such as
    a benefit-year start or a filing day.
    """
    first = np.datetime64(period.start.date, "D")
    last = np.datetime64(period.stop.date, "D")
    last_offset = (last - first).astype(int)
    # Clip before subtracting, so the smallest integer cannot wrap around.
    offsets = clip(np.asarray(days), 1, last_offset + 1) - 1
    return first + offsets.astype("timedelta64[D]")


def read_at_dates(dates, parameters, read):
    """Return each person's ``read`` of the parameter tree at their date.

    ``dates`` holds one date per person, as a NumPy array or any sequence of
    dates or ISO date strings, and must not be empty. It can be any date the
    law keys a rule to, such as a filing date. Numbers are refused: convert a
    day-of-period input with ``benefit_year_start_dates`` first, since NumPy
    would otherwise read day 186 as July 6, 1970. ``read`` receives the parameter
    tree at one date and returns a scalar or an array with one value per
    person. Each distinct date is looked up once. When everyone shares one
    date, the result is that one ``read`` unchanged, which may be a scalar, so
    broadcast the result rather than index it.

    Finish each person's arithmetic and comparisons inside ``read`` (for
    example, compare wages with the threshold there), and return values of one
    type from every date. Each person then gets exactly what a formula reading
    their date gives, including Core's float32 arithmetic, whatever dates the
    rest of the population has. A Python float returned for a population with
    several dates becomes a float64 array, and a comparison with float32
    inputs made outside ``read`` can then differ at amounts in cents.
    """
    raw = np.asarray(dates)
    if raw.size == 0:
        raise ValueError("read_at_dates needs at least one date.")
    if raw.dtype.kind in "biuf":
        raise TypeError(
            "read_at_dates takes dates, not day numbers; convert a "
            "day-of-period input with benefit_year_start_dates first."
        )
    dates = raw.astype("datetime64[D]")
    result = None
    for date in np.unique(dates):
        value = read(parameters(str(date)))
        result = value if result is None else where(dates == date, value, result)
    return result


def read_at_benefit_year_start(person, period, parameters, read):
    """Return each person's ``read`` of the parameters on their benefit-year start.

    Use it only for amounts the law fixes for a whole benefit year, from the
    day the benefit year begins. Amounts that change for every week paid,
    whatever the benefit year, need a weekly reading instead, and amounts the
    law keys to the filing or determination date need that date, passed to
    ``read_at_dates``.

    ``read`` follows the contract of ``read_at_dates``: finish each person's
    arithmetic and comparisons inside it, and return values of one type from
    every date.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.size(days) == 0:
        return read(parameters(period))
    dates = benefit_year_start_dates(days, period)
    return read_at_dates(dates, parameters, read)
