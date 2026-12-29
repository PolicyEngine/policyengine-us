"""Formula branches that calculate one period, under overridden inputs.

A policyengine-core branch starts from every array its parent has cached when
the branch is created and never sees the parent's later calculations.
``set_input`` on the branch drops calculated values that may depend on the
overridden variable (core's ``Simulation._drop_values_that_may_depend_on``
decides which), which can include a choice the caller wants the branch to
keep; pass such a choice as an input (as ``get_itemization_branch`` does for
the claim of right method). A branch kept from another period also answers
this period from a copy taken before any of this period was calculated, unlike
the branch a simulation calculating only this period would create, so a later
year came out differently when an earlier year had been calculated first.

``get_override_branch`` makes the override reach every value the branch
calculates:

- A branch serves one period. Asked for another period, it is created again
  from the parent as the parent stands then, as a simulation calculating only
  that period would create it.
- When the branch is created, it keeps the parent's cache only if the parent
  has no value yet for any overridden variable and period. A cached value
  cannot have been calculated from a value that did not exist, so the
  parent's cache is then safe to share; this is the usual case, where a
  formula branches while its parent is still calculating the variable the
  branch overrides. Otherwise the branch drops every array it copied except
  inputs, each for the periods it was set for, and calculates the rest
  itself. A parent value equal to the override is not enough: the parent's
  cache can predate a later change to another input.
- A branch reused within its period with different inputs is created again.
- A caller can ask the branch never to keep the parent's calculated values
  (``inherit_calculated=False``). The parent can hold a value that depends on
  the overridden variable although it has no value for that variable yet:
  one it calculated in another branch, which chose the overridden variable
  for itself. The branches that fix the claim of right method (26 U.S.C.
  1341) start from inputs for that reason.

``get_branch_for_period`` is the same with no inputs, for branches that
change the tax-benefit system rather than inputs: the caller swaps the system
and drops the values of the formula variables it recalculates with
``drop_recomputed_values``, which keeps plain inputs.

``temporary_override_branch`` is for a formula that needs its branch only for a
moment: it opens one for a ``with`` block, then removes and empties it.
"""

from contextlib import contextmanager
from typing import Callable, Dict, Iterable, Iterator, Optional, Set, Tuple, Union
from weakref import WeakKeyDictionary, WeakSet

import numpy as np
from policyengine_core.periods import ETERNITY, Period
from policyengine_core.periods import period as to_period
from policyengine_core.populations import Population
from policyengine_core.simulations import Simulation

Override = Union[np.ndarray, Tuple[Period, np.ndarray]]

# What a simulation keeps outside its populations that can hold arrays, and
# its reference to its tax-benefit system.
_HELD_OUTSIDE_POPULATIONS = (
    "_fast_cache",
    "_behavioral_response_measurements",
    "_ltss_csra_resolved_cache",
    "_ltss_explicit_companion_override_masks",
    "branch_overrides",
    "tax_benefit_system",
)

# The branches ``get_override_branch`` has replaced, under the simulation each
# was made from. The references are weak, so this keeps none of them alive.
_REPLACED: "WeakKeyDictionary[Simulation, WeakSet[Simulation]]" = WeakKeyDictionary()


def _overrides(period: Period, inputs: Dict[str, Override]):
    for variable, value in inputs.items():
        if isinstance(value, tuple):
            input_period, value = value
            yield variable, to_period(input_period), np.asarray(value)
        else:
            yield variable, period, np.asarray(value)


def _is_known(simulation: Simulation, variable: str, period: Period) -> bool:
    holder = simulation.get_holder(variable)
    if holder.variable.is_neutralized:
        return False
    return holder.get_array(period, simulation.branch_name) is not None


def _input_keys(branch: Simulation) -> Set[Tuple[str, str, Period]]:
    """The (variable, branch name, period) keys ``branch`` reads as inputs.

    policyengine-core records each key that ``set_input`` stores, whether
    from the dataset, the situation or a branch. ``branch`` reads its own
    keys and its ancestors'.
    """
    visible_branches = set(branch._get_visible_branch_names())
    source_branches = set()
    source_names = ()
    if getattr(
        branch.tax_benefit_system, "_social_security_input_compatibility", False
    ):
        # Initial public benefit sources are genuine Core inputs stored on
        # reserved branches, so public formulas can apply same-year levers.
        # Keep them when clearing a branch's inherited formula results.
        from policyengine_us.tools.social_security_inputs import (
            SOCIAL_SECURITY_COMPONENTS,
            _SOURCE_BRANCH,
        )

        source_names = SOCIAL_SECURITY_COMPONENTS
        source_branches = {f"{_SOURCE_BRANCH}{name}" for name in visible_branches}
    return {
        key
        for key in getattr(branch, "_user_input_keys", set())
        if key[1] in visible_branches
        or (
            key[0] in source_names
            and key[1] in source_branches
            and branch.get_holder(key[0])._stores_user_input(key[2], key[1])
        )
    }


def has_input(simulation: Simulation, variable: str, period: Period) -> bool:
    """Whether ``set_input`` stored ``variable`` for ``period``.

    That is, on ``simulation`` or a branch it reads, whether from the dataset,
    the situation or a later call. An eternal variable matches any period.
    """
    period = to_period(period)
    eternal = (
        simulation.tax_benefit_system.variables[variable].definition_period == ETERNITY
    )
    return any(
        name == variable and (eternal or input_period == period)
        for name, _, input_period in _input_keys(simulation)
    )


def drop_inherited_values(
    branch: Simulation, variables: Optional[Iterable[str]] = None
) -> None:
    """Delete every array ``branch`` holds except inputs.

    An array is kept only if ``set_input`` stored it, on this branch or one it
    reads, for that variable and period. A value calculated for one period is
    dropped even when the same variable is an input for another period.
    ``variables``, if given, limits this to those variables.
    """
    input_keys = _input_keys(branch)
    only = None if variables is None else set(variables)
    # An eternal variable stores every period under one key, while the input
    # key records the period it was set for, so match it by branch only.
    eternal_inputs = {(name, branch_name) for name, branch_name, _ in input_keys}
    for population in branch.populations.values():
        for name, holder in population._holders.items():
            if only is not None and name not in only:
                continue
            eternal = holder.variable.definition_period == ETERNITY
            for branch_name, known_period in holder.get_known_branch_periods():
                if (
                    (name, branch_name) in eternal_inputs
                    if eternal
                    else (name, branch_name, known_period) in input_keys
                ):
                    continue
                # Exact key: ``Holder.delete_arrays`` would also delete any
                # input stored at a sub-period of ``known_period``.
                key = f"{branch_name}:{known_period}"
                holder._memory_storage._arrays.pop(key, None)
                if holder._disk_storage is not None:
                    holder._disk_storage._files.pop(
                        f"{branch_name}_{known_period}", None
                    )
    branch._fast_cache = {}


def drop_recomputed_values(
    branch: Simulation,
    name_parts: Iterable[str],
    *,
    preserve_inputs: Iterable[str] = (),
) -> None:
    """Drop the values of formula variables a pinned-rules branch recalculates.

    A branch that swaps in a pinned tax-benefit system recalculates every
    formula variable whose name contains one of ``name_parts``. By default this
    also drops supplied current-law amounts. For exact variable names in
    ``preserve_inputs``, keep only values supplied for that branch and period
    or inherited as inputs. Plain inputs such as ``takes_up_eitc`` always stay.
    """
    name_parts = tuple(name_parts)
    recomputed = {
        name
        for name, variable in branch.tax_benefit_system.variables.items()
        if any(part in name for part in name_parts)
        and (variable.formulas or variable.adds or variable.subtracts)
    }
    keep_inputs = recomputed.intersection(preserve_inputs)
    if keep_inputs:
        drop_inherited_values(branch, keep_inputs)
    for name in recomputed - keep_inputs:
        branch.delete_arrays(name)


def get_override_branch(
    simulation: Simulation,
    name: str,
    period: Period,
    inputs: Dict[str, Override],
    inherit_calculated: bool = True,
) -> Simulation:
    """Return ``simulation``'s branch ``name`` for ``period``, with ``inputs`` set.

    ``inputs`` maps each overridden variable to its value for ``period``, or
    to a ``(period, value)`` pair for another period (e.g. a month). With
    ``inherit_calculated=False`` a new branch keeps only inputs, whether or
    not the parent has calculated an overridden variable.
    """
    period = to_period(period)
    overrides = list(_overrides(period, inputs))
    if name == simulation.branch_name:
        # Already inside this branch (core's get_branch returns the
        # simulation itself): only the inputs need setting.
        for variable, input_period, value in overrides:
            simulation.set_input(variable, input_period, value)
        return simulation
    branch = simulation.branches.get(name)
    if branch is not None and (
        getattr(branch, "branch_period", None) != period
        or not _same_overrides(branch, overrides)
    ):
        del simulation.branches[name]
        _REPLACED.setdefault(simulation, WeakSet()).add(branch)
        branch = None
    if branch is None:
        parent_knows_override = any(
            _is_known(simulation, variable, input_period)
            for variable, input_period, _ in overrides
        )
        with setting_up_branch(simulation, name) as branch:
            branch.branch_period = period
            if parent_knows_override or not inherit_calculated:
                drop_inherited_values(branch)
            for variable, input_period, value in overrides:
                branch.set_input(variable, input_period, value)
            branch.branch_overrides = overrides
    return branch


def _same_overrides(branch: Simulation, overrides) -> bool:
    previous = getattr(branch, "branch_overrides", None)
    if previous is None or len(previous) != len(overrides):
        return False
    return all(
        variable == previous_variable
        and input_period == previous_period
        and np.array_equal(value, previous_value)
        for (variable, input_period, value), (
            previous_variable,
            previous_period,
            previous_value,
        ) in zip(overrides, previous)
    )


def get_branch_for_period(
    simulation: Simulation, name: str, period: Period
) -> Simulation:
    """Return ``simulation``'s branch ``name`` for ``period``, created per period.

    For branches that change the tax-benefit system rather than inputs: the
    caller swaps the system and drops the formula variables it recalculates
    with ``drop_recomputed_values``. Within
    a period the branch is shared; a branch left from another period is
    dropped and created again from the parent as it stands now.
    """
    return get_override_branch(simulation, name, period, {})


def release_branch(branch: Simulation) -> None:
    """Empty a branch that the formula which opened it has finished with.

    Removing a branch from ``branches`` does not free its memory. While a
    calculation runs, policyengine-core records every branch created during it,
    and keeps the records until the outermost calculation returns. This drops
    what the recorded object holds, and leaves what core compares in its
    records: names, parents, child branches and counts of inputs. Arrays
    already read from the branch keep their values. The branch can't calculate
    afterwards, because it no longer has a tax-benefit system.

    Branches created from it, at any depth, are emptied too, and so are those
    ``get_override_branch`` has replaced; one it only refers to, such as a
    shared current-law copy, is not. If a calculation is still running in any
    of them, nothing is emptied.

    Pass a branch, never the main simulation: that is emptied without an error.
    """
    family = [branch]
    for member in family:
        children = [*member.branches.values(), *_REPLACED.get(member, ())]
        family += [child for child in children if child.parent_branch is member]
    if any(member._open_frames for member in family):
        return
    for member in family:
        for population in member.populations.values():
            population._holders.clear()
        state = vars(member)
        for name, value in list(state.items()):
            if name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):
                del state[name]
        member.populations = {}


@contextmanager
def setting_up_branch(simulation: Simulation, name: str) -> Iterator[Simulation]:
    """Open the branch ``name`` for the block that sets it up. If the block
    raises, its caller never gets the branch, so remove and empty it (see
    ``release_branch``), unless it was there before.
    """
    known = simulation.branches.get(name)
    branch = simulation.get_branch(name)
    try:
        yield branch
    except BaseException:
        if branch is not known and branch is not simulation:
            simulation.branches.pop(name, None)
            release_branch(branch)
        raise


@contextmanager
def released(opened) -> Iterator[Simulation]:
    """Enter ``opened``, a context manager that gives a branch, and empty the
    branch once ``opened`` has ended (see ``release_branch``).
    """
    branch = None
    try:
        with opened as branch:
            yield branch
    finally:
        if branch is not None:
            release_branch(branch)


@contextmanager
def open_temporarily(
    simulation: Simulation, name: str, open_branch: Callable[[], Simulation]
) -> Iterator[Simulation]:
    """Give the branch ``open_branch`` makes under ``name`` for one block, then
    remove it and empty it (see ``release_branch``), even if the block raises.

    A branch ``simulation`` already holds under ``name`` is set aside for the
    block and put back as it was. In a simulation that is itself called
    ``name``, core gives that simulation, which is neither removed nor emptied.
    """
    held = simulation.branches.pop(name, None)
    branch = None
    try:
        branch = open_branch()
        yield branch
    finally:
        # If opening failed, core may have registered the branch before that.
        # A read-only simulation never registers one, so there ``open_branch``
        # has to discard it (see ``setting_up_branch``).
        registered = simulation.branches.get(name)
        branch = registered if branch is None else branch
        if branch is not None and branch is not simulation:
            if registered is branch:
                del simulation.branches[name]
            release_branch(branch)
        if held is not None:
            simulation.branches[name] = held


def temporary_override_branch(
    simulation: Simulation, name: str, period: Period, inputs: Dict[str, Override]
):
    """``get_override_branch`` for one ``with`` block (see ``open_temporarily``)."""
    return open_temporarily(
        simulation, name, lambda: get_override_branch(simulation, name, period, inputs)
    )
