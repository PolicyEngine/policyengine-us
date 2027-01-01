"""Read a calculated parameter's inputs as the parameters they are.

The functions in this package take policyengine-core's ``CalculationInputs``.
``InputSeries`` gives one declared input, the parameter's own law values, or a
copy of another policy amount's law values that the metadata's ``arguments``
hold, the things a function reads of a ``Parameter``: its value on a date, and
its dated values in ``values_list``, newest first.

Core calculates a parameter again after a policy changes one of its inputs, so
a calculation names only indexes, forecasts and totals as inputs. It reads each
policy amount it starts from as a copy in ``arguments``, which a policy doesn't
change: the copy names the amount (``copy_of``), holds its law values
(``values``) and, if the amount grows from an index, its growth block
(``uprating``). Core grows the copy from the declared index as it grows the
amount, so without a policy the copy has the amount's values.
"""

from __future__ import annotations

import bisect
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, NamedTuple

from policyengine_core.parameters import ParameterNode, uprate_parameters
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

    @classmethod
    def of_copy(cls, inputs: CalculationInputs, argument: str) -> InputSeries:
        """The copy of a policy amount that ``arguments[argument]`` holds:
        its law values, and the values after them that its growth block, if
        it has one, gives from the declared index it names."""
        copy = inputs.arguments[argument]
        values = {str(date): value for date, value in copy["values"].items()}
        growth = copy.get("uprating")
        if growth is not None:
            try:
                values = _grown(values, _plain(growth), inputs)
            except ValueError as error:
                raise ValueError(
                    f"Growing {inputs.path}'s copy of {copy['copy_of']} (its "
                    f"argument {argument!r}): {error}"
                ) from error
        return cls.of_values(copy["copy_of"], values)

    @classmethod
    def of_values(cls, name: str, values: Mapping[str, Any]) -> InputSeries:
        """The values ``values`` gives by date."""
        newest_first = sorted(values.items(), reverse=True)
        return cls(name, [_DatedInput(date, value) for date, value in newest_first])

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


class _DatedInput(NamedTuple):
    """A dated value, under the names core's ``DatedValue`` gives them."""

    date: str
    value: Any


# Where ``_grown`` places the copy in the tree it grows.
_GROWN_COPY = "copy"


def _grown(
    values: dict[str, Any], growth: dict, inputs: CalculationInputs
) -> dict[str, Any]:
    """``values``, with the values that core gives after them by the growth
    block ``growth``, from the declared index it names."""
    index = growth["index"]["parameter"]
    index_values = {
        entry.date: entry.value
        for entry in inputs.input_values(index)
        if entry.value is not None
    }
    tree = ParameterNode(
        "",
        data=_nested(
            {
                index: {"values": index_values},
                _GROWN_COPY: {"values": values, "metadata": {"uprating": growth}},
            }
        ),
    )
    uprate_parameters(tree)
    return {
        entry.instant_str: entry.value
        for entry in tree.get_child(_GROWN_COPY).values_list
    }


def _nested(data_by_path: dict[str, dict]) -> dict:
    """Parameter data placed at the dotted paths that key it."""
    root: dict = {}
    for path, data in data_by_path.items():
        *parents, name = path.split(".")
        node = root
        for parent in parents:
            node = node.setdefault(parent, {})
        node[name] = data
    return root


def _plain(value: Any) -> Any:
    """``value`` with each mapping in it a ``dict``, as a parameter's data is."""
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def january(year: int) -> str:
    """The date a yearly value starts on."""
    return f"{year}-01-01"
