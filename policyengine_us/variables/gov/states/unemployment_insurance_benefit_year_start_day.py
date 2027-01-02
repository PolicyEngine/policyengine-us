from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class unemployment_insurance_benefit_year_start_day(Variable):
    value_type = int
    entity = Person
    label = "Unemployment insurance benefit year start day"
    documentation = (
        "Day of the modeled period on which the claimant's regular state "
        "unemployment insurance benefit year begins, counting the period's "
        "first day (January 1 for a calendar year) as day 1; most states "
        "start it on the Sunday of the week the claim takes effect. A direct "
        "input that PolicyEngine cannot derive from annual data. State models "
        "that use it read the amounts their law fixes for a whole benefit "
        "year, such as the minimum and maximum weekly benefit, on this day. "
        "Zero, the default, reads the period's first day, the same amounts an "
        "annual period reads without it. A day after the end of the period "
        "reads its last day. A start before the earliest amounts a state "
        "model holds reads those earliest amounts. "
        "Kansas, Montana, North Dakota and Ohio count a negative day back from "
        "the period's first day for the whole claim, so in 2027 a value of -208 "
        "is June 7, 2026. "
        "The District of Columbia counts it back only for the highest possible "
        "earlier weekly amount, if none is entered. "
        "Alaska uses the start day for first and repeat claims, together with "
        "unemployment_insurance_benefits_already_paid (see ak_ui). For a repeat "
        "claim with no earlier weekly amount entered, a negative day means that "
        "Idaho, Mississippi, Nevada and South Carolina pay nothing, and that "
        "Utah tests pay as in the year before. "
        "For requalification in "
        "Hawaii, Louisiana, Connecticut, Maine and Rhode Island, count a "
        "negative day back from the first day. In 2027, -292 means January "
        "1, 2027 less 292 days, or March 15, 2026. Uses that this text doesn't "
        "name read a negative day as the first day. Connecticut, Hawaii, Maine, Rhode "
        "Island and Wyoming pay the rate of the claim's own benefit year. "
        "Louisiana payments still use the modeled year's rates. If the head and the spouse both "
        "enter a day, Connecticut and Maine work out from the two days the "
        "weeks in which only one of them is paid, for the allowances for "
        "dependents. For 2021 Maine also reads from it whether a claim came "
        "before the allowance rose on October 18. "
        "Louisiana and Maine set the maximum by the day of filing, which can "
        "be up to 20 days after the start in Louisiana and 34 in Maine. If it "
        "changes within those days and that decides the test, the claim keeps "
        "the January 1 result. "
        "In Maine a claim that starts up to 34 days before a new maximum also "
        "keeps January 1's maximum. "
        "In Louisiana and Maine a continuing partial claim "
        "keeps a January 1 refusal if paying at the annual rate could more "
        "than double the regular weekly benefit. In Rhode Island a claim keeps "
        "the January 1 result if weekly earnings are at or above its own weekly "
        "benefit amount, the one at the start day's maximum. Enter "
        "weeks_unemployed for the remaining weeks in this period, "
        "including the modeled waiting week where applicable. Weeks after the "
        "end of the benefit year don't count (in Alaska it can have 53 weeks). "
        "In Ohio, add no waiting week for a claim that was paid before this period. "
        "South Dakota, Delaware and Utah count a negative day back too, for the "
        "limits of the weekly amount, which hold for the whole claim, and Utah also "
        "for the wages that a claim needs. In Alaska, Connecticut, Delaware, the "
        "District of Columbia, Hawaii, Idaho, Kansas, Louisiana, Maine, "
        "Mississippi, Montana, Nevada, New Jersey, North Dakota, Rhode Island, "
        "South Carolina, South Dakota, Utah and Wyoming a claim with a negative "
        "day also keeps the base-period wages of the year it began, if none are "
        "entered for a later year. If no day is "
        "entered, Delaware reads December 31's maximum. "
        "Enter zero when benefits are exhausted. Wyoming, Hawaii, Kansas, Maine, "
        "Montana, Alaska, New Jersey, South Dakota and Utah "
        "take what the claim was paid before the period off its maximum benefit, if "
        "the entries show it (see ks_ui, me_ui_benefits_already_paid, mt_ui, "
        "ak_ui, nj_ui, sd_ui and ut_ui). "
        "Ohio does too, if that amount is entered and above zero (see oh_ui). "
        "In the other states no balance carries over, so a last "
        "payment that the yearly maximum cuts short is paid in full. A value "
        "set for one year does not carry over to later years. It is the "
        "benefit year's start, not the day the claim was filed or determined; "
        "a rule the law keys to one of those days needs its own input."
        " New Jersey's weekly maximum follows the year the claim starts "
        "(see nj_ui). New Jersey counts a negative day "
        "back from the first day, pays only the weeks left of "
        "the 52 and subtracts prior payments from the maximum. Enter actual "
        "unemployment_insurance_benefits_already_paid including $0 if unpaid. "
        "A blank or -1 estimates only completed weeks on a matching claim "
        "and deducts nothing without a match. Count only this claim's weeks "
        "in each year and enter nj_ui_gross_weekly_earnings for partial work "
        "each year, including zero when work ends."
    )
    unit = "day"
    definition_period = YEAR
    default_value = 0

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook. Days count
        # from each period's first day, so day 187 of 2025 (July 6, 2025)
        # carried into 2026 would read July 6, 2026.
        return simulation.calculate(variable_name, period)


def benefit_year_start_dates(days, period):
    """Return the calendar date of each day-of-period number in a period.

    Day 1 is the period's first day, and so is day 0, the default. Negative
    days give the first day here. The five requalification tests handle them
    separately. Days past the end give the last day. It
    serves any day-of-period input, such as a benefit-year start or a filing
    day. It reads a single day or a one-dimensional array of integer days, an
    ndarray subclass included, as plain integers. An array with more than one
    dimension, which does not give one day per person, or a masked array with
    a masked day raises ValueError. For a non-empty array it returns the plain
    one-dimensional ``datetime64[D]`` array ``read_at_dates`` takes.
    """
    first = np.datetime64(period.start.date, "D")
    last = np.datetime64(period.stop.date, "D")
    last_offset = (last - first).astype(int)
    # Core keeps an ndarray subclass given as input, so read the days as a
    # plain array, after making sure no mask hides one.
    if np.ma.is_masked(days):
        raise ValueError("benefit_year_start_dates needs a day for every person.")
    days = np.asarray(days)
    if days.ndim > 1:
        raise ValueError("benefit_year_start_dates needs one day per person.")
    days = days.reshape(-1)
    # Clip before subtracting, so the smallest integer cannot wrap around.
    offsets = clip(days, 1, last_offset + 1) - 1
    return first + offsets.astype("timedelta64[D]")


def read_at_dates(dates, parameters, read):
    """Return each person's ``read`` of the parameter tree at their date.

    ``dates`` is a plain one-dimensional NumPy array of native-order
    ``datetime64[D]`` with one date per person, as
    ``benefit_year_start_dates`` returns: turn a filing day or other
    day-of-period input into dates with it first. Any other type, including
    an ndarray subclass such as a masked array, or any other dtype raises
    TypeError; another shape, an empty array or a missing date (NaT) raises
    ValueError. Either way, no parameter is read. ``read`` receives the parameter tree at one date
    and returns a scalar or an array with one value per person. Each distinct
    date is looked up once. When everyone shares one date, the result is that
    one ``read`` unchanged, which may be a scalar, so broadcast the result
    rather than index it.

    Finish each person's arithmetic and comparisons inside ``read`` (for
    example, compare wages with the threshold there), and return values of one
    type from every date. Each person then gets exactly what a formula reading
    their date gives, including Core's float32 arithmetic, whatever dates the
    rest of the population has. A Python float returned for a population with
    several dates becomes a float64 array, and a comparison with float32
    inputs made outside ``read`` can then differ at amounts in cents.
    """
    # An exact type check: a masked array is an ndarray whose mask would hide
    # a missing date from the NaT check.
    if type(dates) is not np.ndarray or dates.dtype != np.dtype("datetime64[D]"):
        raise TypeError(
            "read_at_dates takes a plain NumPy datetime64[D] array; convert day "
            "numbers with benefit_year_start_dates first."
        )
    if dates.ndim != 1 or dates.size == 0:
        raise ValueError("read_at_dates needs a one-dimensional array of dates.")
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
    every date. A simulation with no people reads ``parameters(period)``. Days
    in any shape but one dimension raise ValueError before any lookup.
    """
    days = person("unemployment_insurance_benefit_year_start_day", period)
    # Core checks only an input's length, so an (N, 2) or (N, 0) array can
    # reach here; refuse it before the empty-population shortcut.
    if np.ndim(days) != 1:
        raise ValueError(
            "unemployment_insurance_benefit_year_start_day needs one day per person."
        )
    if np.size(days) == 0:
        return read(parameters(period))
    dates = benefit_year_start_dates(days, period)
    return read_at_dates(dates, parameters, read)


def with_blank_start_day(person, period, parameters, variables):
    """Return ``variables`` as they would be if every start day were blank.

    A blank day reads the period's first day. A state model can fall back on that
    result for a claim that its inputs don't describe well enough.

    ``variables`` names the state's own yearly variables that depend on the start
    day, each after the ones it reads. Their formulas run again with a blank day,
    and read everything else as entered. One that is entered for the period keeps
    its entered values. The result maps each name to an array. A ``defined_for``
    applies if it is one of the names; the caller covers others.
    """
    blank = np.zeros_like(
        person("unemployment_insurance_benefit_year_start_day", period)
    )
    return with_start_days(person, period, parameters, variables, blank)


def with_start_days(person, period, parameters, variables, days, inputs=None):
    """Return ``variables`` as they would be if ``days`` were the start days.

    It is with_blank_start_day with a day for each person in place of a blank one.
    ``inputs`` maps the names of other inputs to arrays that take their place too.
    """
    results = {"unemployment_insurance_benefit_year_start_day": days, **(inputs or {})}

    def read(name, when):
        if when == period and name in results:
            return results[name]
        return person(name, when)

    def read_wages(name, when):
        # The claim's own start day says whether it keeps last year's wages.
        if when == period and name in results:
            return results[name]
        return claim_wages(person)(name, when)

    read.claim_wages = read_wages
    for name in variables:
        if has_input_for_period(person.simulation, name, period):
            results[name] = person(name, period)
            continue
        variable = person.simulation.tax_benefit_system.get_variable(name)
        result = variable.get_formula(period)(read, period, parameters)
        if variable.defined_for in results:
            result = where(results[variable.defined_for], result, 0)
        results[name] = result
    return results
