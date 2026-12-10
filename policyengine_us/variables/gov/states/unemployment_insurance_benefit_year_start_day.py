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
        "to later years."
    )
    unit = "day"
    definition_period = YEAR
    default_value = 0

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook: a benefit
        # year that began on day 187 of 2025 says nothing about 2026.
        return simulation.calculate(variable_name, period)


def benefit_year_start_dates(days, period):
    """Return the calendar date of each benefit-year start day in a period."""
    first = np.datetime64(period.start.date, "D")
    last = np.datetime64(period.stop.date, "D")
    last_offset = (last - first).astype(int)
    # Clip before subtracting, so the smallest integer cannot wrap around.
    offsets = clip(np.asarray(days), 1, last_offset + 1) - 1
    return first + offsets.astype("timedelta64[D]")


def read_at_dates(dates, parameters, read):
    """Return each person's ``read`` of the parameter tree at their date.

    ``read`` receives the parameter tree at one date and returns a scalar or
    an array with one value per person. Each distinct date is looked up once.
    When everyone shares one date, the result is that one ``read`` unchanged.
    """
    result = None
    for date in np.unique(dates):
        value = read(parameters(str(date)))
        result = value if result is None else where(dates == date, value, result)
    return result


def read_at_benefit_year_start(person, period, parameters, read):
    """Return each person's ``read`` of the parameters on their benefit-year start.

    Use it only for amounts the law fixes for a whole benefit year. Amounts
    that change for every week paid, whatever the benefit year, need a weekly
    reading instead.

    Apply the rule inside ``read`` (for example, compare wages with the
    threshold there) rather than returning a bare parameter. Each person then
    gets exactly what a formula reading their date gives, including Core's
    float32 arithmetic, whatever dates the rest of the population has. A bare
    parameter returned for a population with several dates becomes a float64
    array, which can compare differently with float32 inputs at amounts in
    cents.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    if np.size(days) == 0:
        return read(parameters(period))
    dates = benefit_year_start_dates(days, period)
    return read_at_dates(dates, parameters, read)
