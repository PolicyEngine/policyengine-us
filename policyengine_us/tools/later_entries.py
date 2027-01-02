"""Remember the arrays that a script sets after its simulation was built.

A simulation keeps the household records that it was built from. Rules read them
to see for whom an amount was entered, because Core fills the blanks with
defaults. The records don't learn of an array that a script sets later with
``simulation.set_input``. Such an array holds a value for everybody, so everybody
counts as having entered one, also if it is the default. An array that a script
read from the simulation, or a copy of it, is an entry only for those whose value
the script has changed.

``system.py`` calls these functions where it already wraps ``Holder.set_input``
and ``Holder.delete_arrays``. It leaves out the arrays that the model sets for
itself and those that are set for another branch. The notes are a dictionary on
the variable's holder. For each period they keep the values, the branch and
which rows the script has never changed. For each entered row they remember
whether its last change covered a longer period. Core copies the notes with
the holder, so a branch or clone made later starts with them.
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


def stored_before(holder, branch_name):
    """What the simulation holds before a script sets an array: the periods with an
    input, and the array of each period, also if the model worked it out.
    """
    arrays = {
        when: holder.get_array(when, branch_name)
        for _, when in holder.get_known_branch_periods()
    }
    return own_input_periods(holder, branch_name), arrays


def _left_as_before(kind, array, stored, now):
    """For whom a script's array repeats the value that the simulation held.

    What a script reads has the simulation's own number format, and so has a copy.
    There a value that didn't change says nothing new. A list, or an array in
    another format, is the script's own and holds an entry for everybody. An array
    that a script changed in place looks unchanged.
    """
    if stored is None or getattr(array, "dtype", None) != stored.dtype:
        return np.zeros(len(now), dtype=bool)
    same = np.asarray(now) == np.asarray(stored)
    if kind is float:
        # -0.0 can stand for a blank, and 0.0 is an entry then.
        same &= np.signbit(now) == np.signbit(stored)
    return same


def note_later_entry(holder, branch_name, period, array, before):
    """Note the periods that an array set for ``period`` has filled.

    ``before`` is what ``stored_before`` returned. When a year is set for a
    monthly variable, Core fills only the months without an input, so a month
    that had one isn't noted. The same goes for a date, which Core reads as the
    month or year that starts there.
    """
    held, arrays = before
    named = _named_period(holder, period)
    period = to_period(period) if named in held else named
    noted = dict(getattr(holder, "_later_entries", {}))
    kind = holder.variable.value_type
    # Core reads a yes, a no or a count written as text, and works out an amount
    # written as a sum. Take its result for these.
    read_by_core = kind in (bool, int) or (kind is float and isinstance(array, str))
    for when in own_input_periods(holder, branch_name):
        if when in held and when != period:
            continue
        values = now = holder.get_array(when, branch_name)
        if when == period and not read_by_core:
            values = np.array(array, ndmin=1)
            if kind is float:
                # Core stores 32 bits. Keep the script's own numbers.
                values = values.astype(np.float64)
        left = _left_as_before(kind, array, arrays.get(when), now)
        longer = np.full_like(left, when != named)
        if when in noted:
            # Compare with this copy before combining the two entry masks.
            previous_longer, previous_values, previous_left, _ = noted[when]
            if kind is float and np.any(left):
                # A copy can round away cents. Check the earlier entry too,
                # because a script can change the stored array in place.
                stored = previous_values.astype(now.dtype, copy=False)
                left &= _left_as_before(kind, array, stored, now)
                values = np.where(left, previous_values, values)
            longer = np.where(left, previous_longer, longer)
            left &= previous_left
        elif left.all():
            continue
        noted[when] = longer, values, left, branch_name
    holder._later_entries = noted


def drop_deleted_entries(holder):
    """Forget the notes on arrays that the holder no longer stores."""
    noted = getattr(holder, "_later_entries", None)
    if noted:
        stored = set(holder.get_known_branch_periods())
        holder._later_entries = {
            when: note for when, note in noted.items() if (note[3], when) in stored
        }


def later_entry(simulation, name, period):
    """Return (longer, values, left) by row, or None without a later entry.

    Where left is true the script never entered a value. Otherwise longer
    says whether the last change named a longer period than this one.

    An array that the model sets on a branch leaves the note as it is.
    """
    # Bare records, without a built simulation, have no holders and no notes.
    get_holder = getattr(simulation, "get_holder", None)
    holder = get_holder and get_holder(name)
    note = getattr(holder, "_later_entries", {}).get(period)
    return note and note[:3]
