"""Use reported when a formula needs to distinguish a missing entry from an
explicit answer, and never compare a stored value with zero to infer entry.

Ask for the variable's definition period, even for a yearly input in a
monthly formula. The website supplies defaults for blank plain inputs, so
a default there can stand for a blank. A list, or an array in another number
format than the simulation's, is an entry for everybody. An array in the
simulation's own format is an entry only for those whose value differs from
the stored one, because it can't be told from a copy.
``later_entries.py`` keeps these arrays.
"""

import numpy as np
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.later_entries import later_entry
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


def defined_by_month(population, name):
    """Whether the variable has an amount for each month, like SSI."""
    holder = population.simulation.get_holder(name)
    return holder.variable.definition_period == MONTH


def entered_values(population, name, period):
    """Return original answers with None for blanks, or None without matching rows."""
    simulation = population.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get(population.entity.plural)
    if not rows or population.count % len(rows):
        return None
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    year = period.start.year
    # A yearly entry of a monthly variable counts for each month of that year.
    keys = (period, period.first_day, period.this_year)

    def counts(when):
        """Whether Core stores an entry with this date for the asked period."""
        if when.unit == DAY and period.unit == YEAR and when in keys:
            # January 1 stands for the year, or for January if there are months.
            return not defined_by_month(population, name)
        # Core stores an entry for July 1 as July's.
        return when in keys

    def read(value):
        if isinstance(value, dict):
            # Core reads "2026-7" and "month:2026-07" as July 2026 too.
            dated = {to_period(k): v for k, v in value.items() if v is not None}
            return next(
                (dated[key] for key in keys if key in dated and counts(key)), None
            )
        if default:
            when = to_period(default)
            if YEAR in (when.unit, period.unit):
                return value if when.start.year == year else None
            return value if when == period else None
        return value

    # The input builder stores wages under their pre-response names.
    base = PRE_RESPONSE_INPUTS.get(name)
    values = []
    for row in rows.values():
        row = row or {}
        value = read(row.get(name))
        if value is None and base:
            value = read(row.get(base))
        values.append(value)
    # Axes repeat the same base population for each point.
    values *= population.count // len(rows)
    # A chart supplies the selected row even when its record is blank.
    for group in situation.get("axes") or ():
        for axis in group:
            if axis["name"] not in (name, base):
                continue
            row = axis.get("index") or 0
            when = axis.get("period") or default
            if 0 <= row < len(rows) and when and counts(to_period(when)):
                cells = slice(row, None, len(rows))
                values[cells] = population(base or name, period)[cells].tolist()
    # An array that a script set after the build has a value for everybody at
    # every point of a chart, so it stands before the records and the chart. Only
    # those whom a copied array left as before keep theirs. A script can set wages
    # under their pre-response names, too.
    for stored in (name, base):
        later = stored and later_entry(simulation, stored, period)
        if later:
            _, array, left = later
            # An amount that a script read from the simulation and set again has
            # only 32 bits. The entered number stands if it is the same in these.
            values = [
                old
                if same or (isinstance(old, float) and float(np.float32(old)) == new)
                else new
                for old, new, same in zip(values, array.tolist(), left.tolist())
            ]
            # A default of -0.0 tells a blank from an entered zero. A blank that a
            # script read and set again stays one.
            variable = simulation.get_holder(stored).variable
            if variable.value_type is float and np.signbit(variable.default_value):
                blank = (array == 0) & np.signbit(array)
                values = [None if b else value for b, value in zip(blank, values)]
            return values
    return values


def reported(population, name, period):
    """Identify rows with their own input visible on this simulation branch."""
    base = PRE_RESPONSE_INPUTS.get(name)
    if not has_input_for_period(population.simulation, name, period) and not (
        base and has_input_for_period(population.simulation, base, period)
    ):
        return np.zeros(population.count, dtype=bool)
    values = entered_values(population, name, period)
    if values is None:
        # Flat inputs and direct array writes without rows cover the population.
        return np.ones(population.count, dtype=bool)
    return np.array([value is not None for value in values])
