"""Remember the arrays that a script sets after its simulation was built.

A simulation keeps the household records that it was built from. Rules read them
to see for whom an amount was entered, because Core fills the blanks with
defaults. The records don't learn of an array that a script sets later with
``simulation.set_input``. Such an array holds a value for everybody, so everybody
counts as having entered one, also if it is the default. An array that a script
read from the simulation and sets again unchanged isn't an entry.

``system.py`` calls these functions where it already wraps ``Holder.set_input``
and ``Holder.delete_arrays``. It leaves out the arrays that the model sets for
itself and those that are set for another branch. The notes are a dictionary on
the variable's holder: for each period that an array filled, the period that the
script named, the values and the branch. Core copies the notes with the holder,
so a branch or clone made later starts with them.
"""

import numpy as np
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period


def _named_period(holder, period):
    """The month or year that a script names, also if it writes a date.

    Core stores an array set for July 1 as July's, or for January 1 as the year's.
    """
    period = to_period(period)
    unit = holder.variable.definition_period
    if period.unit == DAY and unit in (MONTH, YEAR):
        return period.start.period(unit)
    return period


def own_input_periods(holder, branch_name):
    """The periods for which this very branch, not one above it, holds an input."""
    stored = {
        when
        for branch, when in holder.get_known_branch_periods()
        if branch == branch_name
    }
    return stored.intersection(holder.get_input_periods(branch_name))


def repeats_stored(holder, branch_name, period, array):
    """Whether a script sets again the very array that it read from the simulation.

    Such an array says nothing new about who entered a value. An array or list of
    the script's own does, also if it holds the same values or if the script has
    set it before.
    """
    period = _named_period(holder, period)
    if period in getattr(holder, "_later_entries", {}):
        return False
    stored = holder.get_array(period, branch_name)
    given = np.asarray(array)
    return (
        stored is not None
        and np.shares_memory(given, stored)
        and np.array_equal(given, stored)
    )


def note_later_entry(holder, branch_name, period, array, held):
    """Note the periods that an array set for ``period`` has filled.

    ``held`` are the periods that had an input before. When a year is set for a
    monthly variable, Core fills only the months without an input, so a month
    that had one isn't noted. The same goes for a date, which Core reads as the
    month or year that starts there.
    """
    named = _named_period(holder, period)
    period = to_period(period) if named in held else named
    noted = dict(getattr(holder, "_later_entries", {}))
    kind = holder.variable.value_type
    # Core reads a yes, a no or a count written as text, and works out an amount
    # written as a sum. Take its result for these.
    read_by_core = kind in (bool, int) or (kind is float and isinstance(array, str))
    for when in own_input_periods(holder, branch_name):
        if when == period and not read_by_core:
            values = np.array(array, ndmin=1)
            if kind is float:
                # Core stores 32 bits. Keep the script's own numbers.
                values = values.astype(np.float64)
            noted[when] = period, values, branch_name
        elif when == period or when not in held:
            values = holder.get_array(when, branch_name)
            noted[when] = period, values, branch_name
    holder._later_entries = noted


def drop_deleted_entries(holder):
    """Forget the notes on arrays that the holder no longer stores."""
    noted = getattr(holder, "_later_entries", None)
    if noted:
        stored = set(holder.get_known_branch_periods())
        holder._later_entries = {
            when: note for when, note in noted.items() if (note[2], when) in stored
        }


def later_entry(simulation, name, period):
    """The period that a script named for this input and its values, or None.

    An array that the model sets on a branch leaves the note as it is.
    """
    # Bare records, without a built simulation, have no holders and no notes.
    get_holder = getattr(simulation, "get_holder", None)
    holder = get_holder and get_holder(name)
    note = getattr(holder, "_later_entries", {}).get(period)
    return note and note[:2]
