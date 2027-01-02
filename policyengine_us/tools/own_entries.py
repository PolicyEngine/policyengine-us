"""Use reported when a formula needs to distinguish a missing entry from an
explicit answer, and never compare a stored value with zero to infer entry.

Ask for the variable's definition period, even for a yearly input in a
monthly formula. The website supplies defaults for blank plain inputs, so
a default there can stand for a blank. An array set directly on a household
with individual records is not yet recognized as an entry.
"""

import numpy as np
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


def defined_by_month(population, name):
    """Whether the variable has an amount for each month, like SSI."""
    holder = population.simulation.get_holder(name)
    return holder.variable.definition_period == MONTH


def monthly_share(dated, period):
    """Divide each total over its months after honoring more specific entries."""
    amounts = {}
    spans = []
    for when, value in dated.items():
        if when.unit == DAY and when == when.first_month.first_day:
            amounts.setdefault(when.first_month, value)
        elif when.unit == MONTH and when.size == 1:
            amounts[when] = value
        elif when.unit in (MONTH, YEAR):
            spans.append(when)

    spans.sort(key=lambda when: (when.size_in_months, when != period.this_year))
    months_by_span = {span: span.get_subperiods(MONTH) for span in spans}

    # A determined month can complete an earlier total. Resolve these
    # chains before an estimated share can be mistaken for a known amount.
    while True:
        for span, months in months_by_span.items():
            missing = [month for month in months if month not in amounts]
            if len(missing) == 1:
                known = sum(max(float(amounts.get(month, 0)), 0) for month in months)
                amounts[missing[0]] = max(float(dated[span]) - known, 0)
                break
        else:
            break

    # Compare all unresolved totals before dropping either side of a
    # partial overlap. Keep the requested calendar year as a fallback.
    unresolved = [
        span
        for span, months in months_by_span.items()
        if any(month not in amounts for month in months)
    ]
    for span in unresolved:
        if span != period.this_year and any(
            span.start <= other.stop
            and other.start <= span.stop
            and not span.contains(other)
            and not other.contains(span)
            for other in unresolved
        ):
            continue
        months = months_by_span[span]
        remaining = [month for month in months if month not in amounts]
        if remaining:
            known = sum(max(float(amounts.get(month, 0)), 0) for month in months)
            share = max(float(dated[span]) - known, 0) / len(remaining)
            amounts.update(dict.fromkeys(remaining, share))
    return amounts.get(period)


def entered_values(population, name, period, *, divide_by_month=False):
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
    keys = (period, period.first_day, period.this_year)
    monthly = (
        period.unit == MONTH and period.size == 1 and defined_by_month(population, name)
    )

    def counts(when):
        """Whether Core stores an entry with this date for the asked period."""
        if when.unit == DAY and period.unit == YEAR and when in keys:
            # January 1 stands for the year, or for January if there are months.
            return not defined_by_month(population, name)
        if monthly and when.unit in (MONTH, YEAR):
            return when.contains(period)
        # Core stores an entry for July 1 as July's.
        return when in keys

    def read(value):
        if isinstance(value, dict):
            # Core reads "2026-7" and "month:2026-07" as July 2026 too.
            dated = {to_period(k): v for k, v in value.items() if v is not None}
            if monthly:
                if divide_by_month:
                    return monthly_share(dated, period)
                for key in (period, period.first_day):
                    if key in dated:
                        return dated[key]
                # Keep the calendar year on a tie with a rolling year.
                covering = min(
                    (when for when in dated if counts(when)),
                    key=lambda when: (when.size_in_months, when != period.this_year),
                    default=None,
                )
                return dated.get(covering)
            return next(
                (dated[key] for key in keys if key in dated and counts(key)), None
            )
        if default:
            when = to_period(default)
            if monthly:
                if divide_by_month and value is not None:
                    return monthly_share({when: value}, period)
                return value if counts(when) else None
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
