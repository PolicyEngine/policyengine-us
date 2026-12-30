"""Remember the arrays that a script sets after its simulation was built.

A simulation keeps the household records that it was built from. Rules read them
to see for whom an amount was entered, because Core fills the blanks with
defaults. The records don't learn of an array that a script sets later with
``simulation.set_input``. Such an array holds a value for everybody, so everybody
counts as having entered one, also if it is the default.

``system.py`` calls these functions where it already wraps ``Holder.set_input``
and ``Holder.delete_arrays``, and leaves out the arrays that the model sets for
itself. The note is a set of (branch, period) pairs on the variable's holder.
Core copies it with the holder, so a branch or clone made later starts with it.
"""

from policyengine_core.periods import period as to_period


def own_input_periods(holder, branch_name):
    """The periods for which this very branch, not one above it, holds an input."""
    stored = {
        when
        for branch, when in holder.get_known_branch_periods()
        if branch == branch_name
    }
    return stored.intersection(holder.get_input_periods(branch_name))


def note_later_entry(holder, branch_name, period, held):
    """Note the periods that an array set for ``period`` has filled.

    ``held`` are the periods that had an input before. When a year is set for a
    monthly variable, Core fills only the months without an input, so a month
    that had one isn't noted.
    """
    period = to_period(period)
    filled = {
        (branch_name, when)
        for when in own_input_periods(holder, branch_name)
        if when == period or when not in held
    }
    holder._later_entries = getattr(holder, "_later_entries", frozenset()) | filled


def drop_deleted_entries(holder):
    """Forget the notes on arrays that the holder no longer stores."""
    noted = getattr(holder, "_later_entries", None)
    if noted:
        holder._later_entries = noted.intersection(holder.get_known_branch_periods())


def set_after_build(simulation, name, period):
    """Whether a script has set this array since the simulation was built.

    A branch's holder has only its own notes and those of the simulations above
    it, so an array that the model sets on a branch hides none of them.
    """
    noted = getattr(simulation.get_holder(name), "_later_entries", ())
    return any(when == period for _, when in noted)
