"""National totals per person.

Household weights grow with total population
(``calibration.gov.census.populations.total``). A dollar input that also
grows with a national total, such as a CBO income projection or an IRS
Statistics of Income series, would count population growth twice: once in
the amount and once in the weight. So such an input grows with the total
divided by population, the ``<total>_per_capita`` series beside the total,
and so does a parameter that should keep pace with those incomes. Each such
series is a calculated parameter whose function is ``total_per_person``.
"""

from policyengine_core.parameters.calculated import CalculationInputs

from policyengine_us.parameter_calculations.declared_inputs import InputSeries

POPULATION = "calibration.gov.census.populations.total"


def _per_person(total: float | None, population: float | None) -> float | None:
    """Total over population, or None where either is undefined.

    A None total (a reform can end a series with ``None``), a None population
    or a zero population leaves the series undefined on that date. Holding
    the previous value instead would let an input keep growing on a series
    that no longer exists.
    """
    if total is None or not population:
        return None
    return total / population


def total_per_person(inputs: CalculationInputs) -> dict[str, float | None]:
    """The declared national total divided by population, on every date
    either changes within the dates the total covers.

    The inputs are the total and ``POPULATION``. After the total's last value
    the total is flat only because the projection ends, so the series holds
    its last value there too, and amounts per record stop changing. The dates
    the total covers are those of its values as the tree holds them. So a
    reform that sets the total from a date with no end ends it there, and the
    series holds from that date. Core gives a function the reform's value on
    every later date the law has (``CalculationInputs.input_values``), which
    would make the series fall as population grows instead.
    """
    total_path = next(path for path in inputs.parameters if path != POPULATION)
    total = InputSeries(inputs, total_path)
    population = InputSeries(inputs, POPULATION)
    total_dates = [
        entry.instant_str for entry in inputs.parameters[total_path].values_list
    ]
    first, last = min(total_dates), max(total_dates)
    dates = set(total_dates) | {
        entry.instant_str
        for entry in population.values_list
        if first <= entry.instant_str <= last
    }
    return {date: _per_person(total(date), population(date)) for date in sorted(dates)}
