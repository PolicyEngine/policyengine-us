"""Use reported when a formula needs to distinguish a missing entry from an
explicit answer, and never compare a stored value with zero to infer entry.

Ask for the variable's definition period, even for a yearly input in a
monthly formula. The website supplies defaults for blank plain inputs, so
a default there can stand for a blank. An array set directly on a household
with individual records is not yet recognized as an entry.
"""

import numpy as np
from policyengine_core.periods import YEAR, period as to_period

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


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

    # A yearly entry of a monthly variable counts for each month of that year.
    year = period.start.year
    keys = (str(period), str(period.start), str(year), year)

    def read(value):
        if isinstance(value, dict):
            return next(
                (value[key] for key in keys if value.get(key) is not None), None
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
            when = str(axis.get("period") or default)
            if 0 <= row < len(rows) and when in keys:
                cells = slice(row, None, len(rows))
                values[cells] = population(base or name, period)[cells].tolist()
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
