"""Remember the arrays that a script sets after its simulation was built.

A simulation keeps the household records that it was built from. Rules read them
to see for whom an amount was entered, because Core fills the blanks with
defaults. The records don't learn of an array that a script sets later with
``simulation.set_input``. Such an array holds a value for everybody, so everybody
counts as having entered one, also if it is the default.

``system.py`` calls these functions where it already wraps ``Holder.set_input``
and ``Holder.delete_arrays``. It leaves out the arrays that the model sets for
itself and those that are set for another branch. The notes are a dictionary on
the variable's holder: for each period that an array filled, the period that the
script named, the values and the branch. Core copies the notes with the holder,
so a branch or clone made later starts with them.
"""

import numpy as np
from policyengine_core.periods import period as to_period


def own_input_periods(holder, branch_name):
    """The periods for which this very branch, not one above it, holds an input."""
    stored = {
        when
        for branch, when in holder.get_known_branch_periods()
        if branch == branch_name
    }
    return stored.intersection(holder.get_input_periods(branch_name))


def note_later_entry(holder, branch_name, period, array, held):
    """Note the periods that an array set for ``period`` has filled.

    ``held`` are the periods that had an input before. When a year is set for a
    monthly variable, Core fills only the months without an input, so a month
    that had one isn't noted.
    """
    period = to_period(period)
    noted = dict(getattr(holder, "_later_entries", {}))
    for when in own_input_periods(holder, branch_name):
        if when == period:
            # Core stores 32 bits. Keep the script's own numbers.
            noted[when] = period, np.array(array, ndmin=1), branch_name
        elif when not in held:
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
    note = getattr(simulation.get_holder(name), "_later_entries", {}).get(period)
    return note and note[:2]
