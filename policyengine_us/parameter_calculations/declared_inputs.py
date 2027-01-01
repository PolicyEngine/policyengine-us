"""A calculated parameter's declared inputs, read as the parameters they name."""

from typing import NamedTuple

from policyengine_core.parameters.calculated import CalculationInputs
from policyengine_core.periods import Instant, instant


class DatedEntry(NamedTuple):
    """One dated value of a series, with the names ``Parameter.values_list`` uses."""

    instant_str: str
    value: float | None


class InputSeries:
    """A declared input, read as a ``Parameter`` is read.

    Calling it with a date gives the value in effect on that date, or ``None``
    before its first value, and ``values_list`` holds its dated values, newest
    first. Both read the values core gives the function
    (``CalculationInputs.input_values``), so where a reform changes the input,
    the reform's values are the ones read, on the reform's dates too.
    ``law_values_list`` holds the law's values alone
    (``CalculationInputs.law_values``), with no value that a reform sets or
    that core grows or calculates: where a series ends its observations, for
    example, which a reform doesn't move.
    """

    def __init__(self, inputs: CalculationInputs, path: str):
        self.name = path
        self.values_list = [
            DatedEntry(entry.date, entry.value) for entry in inputs.input_values(path)
        ]
        self.law_values_list = [
            DatedEntry(entry.date, entry.value) for entry in inputs.law_values(path)
        ]

    def __call__(self, date: Instant | str) -> float | None:
        date_text = str(instant(date))
        return next(
            (
                entry.value
                for entry in self.values_list
                if entry.instant_str <= date_text
            ),
            None,
        )


class DeclaredInputs:
    """A calculated parameter's declared inputs, read as a parameter tree.

    ``DeclaredInputs(inputs).gov.bls.cpi.cpi_u`` is the declared input
    ``gov.bls.cpi.cpi_u``, as an ``InputSeries``, and a node on the way to a
    declared input is another ``DeclaredInputs``. Reading any other path
    raises ``AttributeError``, so a function reads only what its file
    declares, and core recalculates it after a reform to any of those.
    """

    def __init__(self, inputs: CalculationInputs, prefix: str = "", series=None):
        self._inputs = inputs
        self._prefix = prefix
        self._series = {} if series is None else series

    def __getattr__(self, name: str):
        path = f"{self._prefix}.{name}" if self._prefix else name
        declared = self._inputs.parameters
        if path in declared:
            if path not in self._series:
                self._series[path] = InputSeries(self._inputs, path)
            return self._series[path]
        if any(other.startswith(f"{path}.") for other in declared):
            return DeclaredInputs(self._inputs, path, self._series)
        raise AttributeError(
            f"{path} isn't one of the inputs that {self._inputs.path} declares."
        )
