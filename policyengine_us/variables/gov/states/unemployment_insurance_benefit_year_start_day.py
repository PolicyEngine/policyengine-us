from policyengine_us.model_api import *

# The earliest day reaches 53 weeks back, the longest benefit year Wyoming
# allows (W.S. 27-3-102(a)(iii)): a benefit year no longer than that which
# began earlier ended before the period's first day. A state whose benefit
# year can run longer needs a lower bound.
EARLIEST_DAY = -371


class unemployment_insurance_benefit_year_start_day(Variable):
    value_type = int
    entity = Person
    label = "Unemployment insurance benefit year start day"
    documentation = (
        "Day of the modeled period on which the claimant's regular state "
        "unemployment insurance benefit year begins, counting the period's "
        "first day (January 1 for a calendar year) as day 1; most states "
        "start it on the Sunday of the week the claim takes effect. A "
        "negative day counts back from the period's first day, for a benefit "
        "year that began before the period and is still open: -1 is the day "
        "before the period starts, so in calendar year 2027, -187 is June 28, "
        "2026. A direct input that PolicyEngine cannot derive from annual "
        "data. State models that use it read the amounts their law fixes for "
        "a whole benefit year, such as the minimum and maximum weekly benefit, "
        "on this day. Zero, the default, reads the period's first day, the "
        "same amounts an annual period reads without it. A day after the end "
        "of the period reads its last day, and a day before -371 (53 weeks "
        "before the first day) reads day -371. A value set for one year does "
        "not carry over to later years. It is the benefit year's start, not "
        "the day the claim was filed or determined; a rule the law keys to "
        "one of those days needs its own input."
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

    Day 1 is the period's first day, and day 0 gives it too. A negative day
    counts back from the first day: -1 is the day before the period starts.
    Days past the end give the last day, and days before ``EARLIEST_DAY``
    (-371, 53 weeks back) give that day. It serves any day-of-period input,
    such as a benefit-year start or a filing day.
    """
    first = np.datetime64(period.start.date, "D")
    last = np.datetime64(period.stop.date, "D")
    last_offset = (last - first).astype(int)
    # Clip before any arithmetic, so the extreme integers cannot wrap around.
    days = clip(np.asarray(days), EARLIEST_DAY, last_offset + 1).astype(np.int64)
    offsets = where(days > 0, days - 1, days)
    return first + offsets.astype("timedelta64[D]")


def read_at_dates(dates, parameters, read):
    """Return each person's ``read`` of the parameter tree at their date.

    ``dates`` is a NumPy datetime64 array with one date per person, such as
    ``benefit_year_start_dates`` returns; any other input raises TypeError,
    and an empty array or a missing date (NaT) raises ValueError. It can hold
    any date the law keys a rule to: turn a filing day or other
    day-of-period input into dates with ``benefit_year_start_dates`` first.
    ``read`` receives the parameter tree at one date and returns a scalar or
    an array with one value per person. Each distinct date is looked up
    once. When everyone shares one date, the result is that one ``read``
    unchanged, which may be a scalar, so broadcast the result rather than
    index it.

    Finish each person's arithmetic and comparisons inside ``read`` (for
    example, compare wages with the threshold there), and return values of one
    type from every date. Each person then gets exactly what a formula reading
    their date gives, including Core's float32 arithmetic, whatever dates the
    rest of the population has. A Python float returned for a population with
    several dates becomes a float64 array, and a comparison with float32
    inputs made outside ``read`` can then differ at amounts in cents.
    """
    if not isinstance(dates, np.ndarray) or dates.dtype.kind != "M":
        raise TypeError(
            "read_at_dates takes a NumPy datetime64 array; convert day "
            "numbers with benefit_year_start_dates first."
        )
    if dates.size == 0:
        raise ValueError("read_at_dates needs at least one date.")
    dates = dates.astype("datetime64[D]")
    if np.isnat(dates).any():
        raise ValueError("read_at_dates needs a date for every person.")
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
