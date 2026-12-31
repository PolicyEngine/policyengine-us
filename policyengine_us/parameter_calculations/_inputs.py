"""Read a calculated parameter's inputs as the parameters they are.

The functions in this package take policyengine-core's ``CalculationInputs``.
``InputSeries`` gives one declared input, or the parameter's own law values,
the two things a function reads of a ``Parameter``: its value on a date, and
its dated values in ``values_list``, newest first.
"""

from __future__ import annotations

import bisect
from typing import TYPE_CHECKING, Any, NamedTuple

from policyengine_core.periods import Instant

if TYPE_CHECKING:
    from collections.abc import Iterable

    from policyengine_core.parameters.calculated import (
        CalculationInputs,
        DatedValue,
    )


class DatedEntry(NamedTuple):
    """One dated value, under the names a ``Parameter``'s values have."""

    instant_str: str
    value: Any


class InputSeries:
    """A parameter's dated values, read as the parameter itself reads them."""

    def __init__(self, name: str, entries: Iterable[DatedValue]):
        self.name = name
        self.values_list = [DatedEntry(entry.date, entry.value) for entry in entries]
        oldest_first = list(reversed(self.values_list))
        self._dates = [entry.instant_str for entry in oldest_first]
        self._values = [entry.value for entry in oldest_first]

    @classmethod
    def of_input(cls, inputs: CalculationInputs, path: str) -> InputSeries:
        """The declared input ``path``, with any reform's values."""
        return cls(path, inputs.input_values(path))

    @classmethod
    def own(cls, inputs: CalculationInputs) -> InputSeries:
        """The parameter's own law values."""
        return cls(inputs.path, inputs.own_values)

    def __call__(self, date: Instant | str) -> Any:
        """The value in force on ``date``: ``None`` before the first value."""
        position = bisect.bisect_right(self._dates, str(date)) - 1
        return self._values[position] if position >= 0 else None

    def years(self) -> list[int]:
        """The years of the dated values, oldest first, each once."""
        return sorted({int(date[:4]) for date in self._dates})

    @property
    def last_year(self) -> int:
        """The year of the last dated value."""
        return int(self.last_entry.instant_str[:4])

    @property
    def last_entry(self) -> DatedEntry:
        """The last dated value, which applies from its own date on, whatever
        day of the year that is. Core grows a parameter from its last law
        value, so a calculation that continues one starts from this."""
        if not self._dates:
            raise ValueError(f"{self.name} has no dated values.")
        return DatedEntry(self._dates[-1], self._values[-1])


def january(year: int) -> str:
    """The date a yearly value starts on."""
    return f"{year}-01-01"
