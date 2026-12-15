"""Read-time Social Security sources without automatic reported inputs.

No automatic reported arrays or per-simulation origin maps are created.

Initial public inputs remain supplied Core inputs on reserved source branches
of their public holders. Those branches are invisible to public calculations,
so benefit factors apply in the initial scored year. Later public inputs stay
normal final overrides. Reported holders expose a read-time source view; Core
still performs its own uprating, casting and derived-result caching.

Explicit sources at or before a requested period take precedence. Snapshot
adapters serialize independent public source values and accept older origin
metadata for compatibility; they never serialize new sequence stamps.
"""

import json
from contextvars import ContextVar
from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from weakref import WeakKeyDictionary, ref

from policyengine_core.data_storage.store_history import (
    advance_sequence_past,
    next_sequence_number,
)
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation import NpEncoder

from policyengine_us.tools.social_security.stage1_gate import (
    SWITCH_READERS as STAGE1_SWITCH_READERS,
    WATCHED as STAGE1_WATCHED,
    plain_period,
    projection_on_at_start,
    switch_change_after_january_1,
    switch_ever_on,
)


SOCIAL_SECURITY_COMPONENTS = (
    "social_security_retirement",
    "social_security_disability",
    "social_security_survivors",
    "social_security_dependents",
)
_REPORTED_COMPONENTS = tuple(f"{name}_reported" for name in SOCIAL_SECURITY_COMPONENTS)
_SOURCE_BRANCH = "__social_security_source__"
_SOURCE_DATA_FILE = "social_security_source_inputs.json"
_LEGACY_DUMP_FILE = "social_security_input_provenance.json"
# Keep the established envelope key so existing complete-snapshot callers
# need not change; version two contains actual source values, never stamps.
_PROVENANCE = "_social_security_input_provenance"
# A snapshot or extracted situation of a simulation over a dataset carries this
# key as true, and this package's builders set the attribute below to the key's
# value, so the simulation built from it still reads its inputs as a dataset's.
_DATASET_INPUTS = "_dataset_inputs"
_DATASET_INPUTS_ATTRIBUTE = "_inputs_from_dataset"
# A dump of a simulation whose inputs came from a dataset holds this file, with
# JSON true, in core's __entities__ directory, which core's restore reads only
# by the names it knows.
_DUMP_MARK_FILE = "dataset_inputs.json"

_initial_social_security_ingress = ContextVar("initial_ss_ingress", default=False)
_initial_social_security_writes = ContextVar("initial_ss_writes", default=None)
_loading_social_security_cache_entries = ContextVar(
    "loading_ss_cache_entries", default=()
)
_reported_request = ContextVar("reported_ss_request", default=None)
_subsampling_social_security_sources = ContextVar(
    "subsampling_ss_sources", default=None
)
# Pending formula returns contain only numbers and weak references. Clone
# resets Core's fast cache; weak simulation keys keep pending stores independent.
# Preserve them across reload while installed Core hooks remain in place.
_pending_fast_returns = globals().get("_pending_fast_returns", WeakKeyDictionary())
_cache_store_number = ContextVar("ss_cache_store_number", default=None)
_PHYSICAL = {}


@dataclass(frozen=True)
class _Value:
    array: object
    branch: str
    tier: str
    registered: bool


def holds_dataset_inputs(simulation):
    """Whether a simulation's inputs came from a dataset: it runs over one, or
    it was built from a snapshot (``export_source_inputs``) or an extracted
    situation (``extract_person``) of a simulation that did, or core's
    ``restore_simulation`` restored it from a dump of one. Core's ``clone``
    copies the attribute, so a branch, a clone and a reform's baseline arm
    give the same answer as the simulation they copy."""
    return bool(
        getattr(simulation, "is_over_dataset", False)
        or getattr(simulation, _DATASET_INPUTS_ATTRIBUTE, False)
    )


def is_attached_baseline_arm(simulation):
    parent = getattr(simulation, "parent_branch", None)
    return getattr(parent, "baseline", None) is simulation


def _dataset_mark(container, source):
    """The dataset mark ``container`` carries: true or false, or false when it
    has none. Any other value raises."""
    if _DATASET_INPUTS not in container:
        return False
    mark = container[_DATASET_INPUTS]
    if not isinstance(mark, bool):
        raise ValueError(
            f"{source} holds {_DATASET_INPUTS} = {mark!r}: the mark must be true or "
            "false."
        )
    return mark


def _enabled(simulation):
    return getattr(
        getattr(simulation, "tax_benefit_system", None),
        "_social_security_input_compatibility",
        False,
    )


def _holder(simulation, name):
    # Never create a holder while Core's dump traverses existing holders.
    persons = getattr(simulation, "persons", None)
    return getattr(persons, "_holders", {}).get(name)


def _branches(simulation, branch_name=None):
    if branch_name is None or branch_name == simulation.branch_name:
        return simulation._get_visible_branch_names()
    return simulation.get_holder(SOCIAL_SECURITY_COMPONENTS[0])._readable_branches(
        branch_name
    )


def _source_branches(simulation, branch_name=None):
    return tuple(
        candidate
        for branch in _branches(simulation, branch_name)
        for candidate in (branch, f"{_SOURCE_BRANCH}{branch}")
    )


def _physical_periods(holder):
    if holder is None:
        return set()
    return {
        period
        for storage in (holder._memory_storage, holder._disk_storage)
        if storage is not None
        for _, period in storage.get_known_branch_periods()
    }


def _physical_value(holder, period, branches, *, registered_only=False):
    """Read supplied values and raw carry seeds, excluding formula caches.

    Core's per-tier input record decides whether an input survives. In
    particular, nonderived memory seeds do not erase a recorded disk input
    from a registered-only snapshot.
    """
    if holder is None:
        return None
    period = holder._storage_period(period)
    keys = getattr(holder.simulation, "_user_input_keys", ())
    for branch in branches:
        for tier, storage in (
            ("memory", holder._memory_storage),
            ("disk", holder._disk_storage),
        ):
            if storage is None or not storage.has(period, branch):
                continue
            if storage.is_derived(period, branch):
                continue
            registered = (
                holder.variable.name,
                branch,
                period,
            ) in keys and holder._stores_user_input(period, branch, tier)
            if not registered_only or registered:
                return _Value(storage.get(period, branch), branch, tier, registered)
    return None


def _explicit_periods(simulation, name, branch_name=None, *, registered_only=False):
    holder = _holder(simulation, name)
    branches = _branches(simulation, branch_name)
    return {
        period
        for period in _physical_periods(holder)
        if _physical_value(holder, period, branches, registered_only=registered_only)
        is not None
    }


def _public_periods(simulation, name, branch_name=None, *, registered_only=False):
    holder = _holder(simulation, name)
    branches = _source_branches(simulation, branch_name)
    return {
        period
        for period in _physical_periods(holder)
        if _physical_value(holder, period, branches, registered_only=registered_only)
        is not None
    }


def _explicit_before(simulation, name, period, branch_name=None):
    period = to_period(period)
    # Core accepts an exact stored compound total before its annual period
    # check, but cannot calculate or uprate another period into that total.
    # An annual explicit source therefore cannot displace an exact multi-year
    # public source. Annual requests retain Core's ordinary source ordering.
    exact_only = period.unit == "year" and period.size > 1
    return any(
        known == period if exact_only else known.start <= period.start
        for known in _explicit_periods(simulation, name, branch_name)
    )


def _allow_fallback(simulation, name, period=None, branch_name=None):
    request = _reported_request.get()
    if request is not None and request[:2] == (simulation, name):
        return request[2]
    return period is None or not _explicit_before(simulation, name, period, branch_name)


def _effective_value(
    simulation, name, period, branch_name=None, *, registered_only=False
):
    explicit = _physical_value(
        _holder(simulation, name),
        period,
        _branches(simulation, branch_name),
        registered_only=registered_only,
    )
    if explicit is not None:
        return explicit, False
    if not _allow_fallback(simulation, name, period, branch_name):
        return None, False
    public = name.removesuffix("_reported")
    source = _physical_value(
        _holder(simulation, public),
        period,
        _source_branches(simulation, branch_name),
        registered_only=registered_only,
    )
    return source, source is not None


def _is_automatic_reported_input(simulation, name, period, *, branch_names=None):
    """Compatibility query computed from surviving sources, without stamps."""
    branch_name = None if branch_names is None else next(iter(branch_names), None)
    _, fallback = _effective_value(simulation, name, period, branch_name)
    return fallback


def _delete_exact(holder, period, branch_name, *, tier=None):
    """Remove one storage slot, preserving compound-period neighbors.

    Core's general delete API also deletes contained periods. Initial routing
    is a representation change and must not delete those other caller inputs.
    """
    period = holder._storage_period(period)
    if tier in (None, "memory"):
        memory = holder._memory_storage
        memory._arrays.pop(f"{branch_name}:{period}", None)
        memory._unmark_dropped_keys()
        memory._stop_sharing_dropped_keys()
        memory._forget_dropped_numbers()
    disk = holder._disk_storage
    if disk is not None and tier in (None, "disk"):
        disk._files.pop(f"{branch_name}_{period}", None)
        disk._forget_dropped_keys()
    recorded = getattr(holder, "_user_input_storage", None)
    if recorded is not None:
        recorded = dict(recorded)
        slot = (branch_name, str(period))
        if tier is None:
            recorded.pop(slot, None)
        elif slot in recorded:
            known_period, locations = recorded[slot]
            recorded[slot] = (known_period, locations - {tier})
        holder._user_input_storage = recorded
    if not holder._stores_user_input(period, branch_name):
        holder.simulation._user_input_keys = {
            key
            for key in getattr(holder.simulation, "_user_input_keys", ())
            if key != (holder.variable.name, branch_name, period)
        }
    holder._evict_fast_cache(period, branch_name)


def _store_source(holder, period, array, branch_name, *, registered=True):
    _PHYSICAL["set"](
        holder,
        period,
        array.copy(),
        branch_name,
        is_input=registered,
    )


def _refresh_input_variables(simulation):
    existing = list(getattr(simulation, "input_variables", ()))
    benefit_names = (*SOCIAL_SECURITY_COMPONENTS, *_REPORTED_COMPONENTS)
    existing = [name for name in existing if name not in benefit_names]
    visible = set(simulation._get_visible_branch_names())
    recorded_names = {
        name
        for name, branch, _ in getattr(simulation, "_user_input_keys", ())
        if branch in visible and name not in benefit_names
    }
    existing.extend(
        name
        for name in sorted(recorded_names)
        if simulation._get_set_input_periods(name)
    )
    for name in benefit_names:
        if simulation._get_set_input_periods(name):
            existing.append(name)
    simulation.input_variables = list(dict.fromkeys(existing))


def migrate_social_security_inputs(
    simulation, *, include_baseline=True, loaded_public_inputs=None
):
    """Route successful initial public stores into invisible source branches.

    A caller-supplied same-period twin keeps the public value as a deliberate
    final override. The independent public source is still preserved, so a
    later raw twin's removal can reveal it again. Composed builders finalize
    only stores belonging to that loading operation.
    """
    moved = set()
    # A loader can fail before Core creates its populations. There are then
    # no successful holder writes to route, including in constructor probes.
    if getattr(simulation, "persons", None) is None:
        return moved
    for name in SOCIAL_SECURITY_COMPONENTS:
        holder = _holder(simulation, name)
        if holder is None:
            continue
        reported = f"{name}_reported"
        for branch in _branches(simulation):
            source_branch = f"{_SOURCE_BRANCH}{branch}"
            for period in tuple(_physical_periods(holder)):
                value = _physical_value(holder, period, (branch,), registered_only=True)
                if value is None:
                    continue
                if loaded_public_inputs is not None:
                    if (name, branch, period) not in loaded_public_inputs:
                        continue
                elif _physical_value(holder, period, (source_branch,)) is not None:
                    # A constructor's second migration must retain later
                    # public overrides and must not reclassify source copies.
                    continue
                explicit = _physical_value(
                    _holder(simulation, reported), period, _branches(simulation)
                )
                # Routing removes an exact public override and exposes its
                # formula. A custom input handler may already have calculated
                # values from that override while the builder was loading.
                _purge_derived_arrays(simulation, name, period)
                _store_source(holder, period, value.array, source_branch)
                if explicit is None:
                    # A local source must also displace inherited public
                    # final overrides in this simulation's private snapshot.
                    # Retain each ancestor's independent public source for
                    # ordinary branch fallback after a later local raw write.
                    for visible in _branches(simulation):
                        inherited = _physical_value(holder, period, (visible,))
                        if inherited is not None and visible != branch:
                            _store_source(
                                holder,
                                period,
                                inherited.array,
                                f"{_SOURCE_BRANCH}{visible}",
                                registered=inherited.registered,
                            )
                        _delete_exact(holder, period, visible)
                moved.add(name)
    _refresh_input_variables(simulation)
    baseline = getattr(simulation, "baseline", None)
    if include_baseline and baseline is not None and baseline is not simulation:
        migrate_social_security_inputs(baseline, include_baseline=False)
    return moved


def _automatic_reported_metadata(
    simulation, *, exported_periods=None, person_indices=None, include_raw=False
):
    """Serialize source data, not automatic provenance or sequence stamps.

    Physical public values are sufficient to reconstruct the read-time view.
    ``projected_reported`` identifies only the compatibility projections in
    the surrounding payload, so reload does not mistake them for new explicit
    twins. It is derived at export and is never kept on the simulation.
    """
    sources = []
    projected = {}
    for public in SOCIAL_SECURITY_COMPONENTS:
        holder = _holder(simulation, public)
        if holder is None:
            continue
        for kind, branches in (
            ("initial", tuple(f"{_SOURCE_BRANCH}{b}" for b in _branches(simulation))),
            ("override", tuple(_branches(simulation))),
        ):
            for period in _physical_periods(holder):
                value = _physical_value(
                    holder, period, branches, registered_only=not include_raw
                )
                if value is None:
                    continue
                array = value.array
                if person_indices is not None:
                    array = array[person_indices]
                sources.append(
                    {
                        "name": public,
                        "period": str(period),
                        "kind": kind,
                        "values": array,
                        "registered": value.registered,
                    }
                )
        reported = f"{public}_reported"
        for period in _public_periods(simulation, public, registered_only=True):
            if (
                exported_periods is not None
                and (reported, str(period)) not in exported_periods
            ):
                continue
            value, fallback = _effective_value(
                simulation, reported, period, registered_only=True
            )
            if value is not None and fallback:
                projected.setdefault(reported, []).append(str(period))
    if not sources and not projected:
        return None
    return json.loads(
        json.dumps(
            {"version": 2, "public_sources": sources, "projected_reported": projected},
            cls=NpEncoder,
        )
    )


def _restore_automatic_reported_metadata(simulation, metadata, *, dumped=False):
    """Accept old automatic projections; restore new independent public data."""
    if metadata is None:
        return
    if not isinstance(metadata, dict) or metadata.get("version") not in (1, 2):
        raise ValueError("Unsupported Social Security source-data version")
    if metadata["version"] == 1:
        # Older snapshots stored real automatic reported arrays. Move those
        # values into independent public source slots and remove their copies.
        for name, periods in metadata.get("automatic_reported", {}).items():
            if name not in _REPORTED_COMPONENTS or not isinstance(periods, list):
                raise ValueError("Invalid legacy Social Security source data")
            holder = _holder(simulation, name)
            for text in periods:
                period = to_period(text)
                value = _physical_value(holder, period, _branches(simulation))
                if value is None:
                    continue
                source = simulation.get_holder(name.removesuffix("_reported"))
                _store_source(
                    source,
                    period,
                    value.array,
                    f"{_SOURCE_BRANCH}{simulation.branch_name}",
                    registered=value.registered,
                )
                _delete_exact(holder, period, value.branch)
    else:
        for name, periods in metadata.get("projected_reported", {}).items():
            if name not in _REPORTED_COMPONENTS or not isinstance(periods, list):
                raise ValueError("Invalid projected Social Security source")
            holder = _holder(simulation, name)
            if holder is not None:
                for text in periods:
                    for branch in _branches(simulation):
                        _delete_exact(holder, to_period(text), branch)
        import numpy as np

        for entry in metadata.get("public_sources", ()):
            name, kind = entry.get("name"), entry.get("kind")
            if name not in SOCIAL_SECURITY_COMPONENTS or kind not in (
                "initial",
                "override",
            ):
                raise ValueError("Invalid Social Security public source")
            branch = simulation.branch_name
            if kind == "initial":
                branch = f"{_SOURCE_BRANCH}{branch}"
            _store_source(
                simulation.get_holder(name),
                to_period(entry["period"]),
                np.asarray(entry["values"]),
                branch,
                registered=True if dumped else entry.get("registered", True),
            )
    _refresh_input_variables(simulation)


def _select_subsample_sources(simulation, metadata, person_ids):
    """Apply Core's retained person rows to independent public source data.

    Core keeps selected IDs and adjusts weights rather than duplicating rows.
    Using those IDs also follows its entity rebuild when the original IDs are
    nonconsecutive or the retained groups have different original sizes.
    """
    if metadata is None:
        return None
    positions = {person_id: index for index, person_id in enumerate(person_ids)}
    retained = [positions[person_id] for person_id in simulation.persons.ids]
    return {
        **metadata,
        "public_sources": [
            {
                **entry,
                "values": [entry["values"][index] for index in retained],
            }
            for entry in metadata.get("public_sources", ())
        ],
    }


def _remember_weak_return(entries, key, number, array):
    def forget(reference):
        current = entries.get(key)
        if current is not None and current[1] is reference:
            entries.pop(key, None)

    entries[key] = (number, ref(array, forget))


def _restore_formula_fast_cache(values, numbers):
    if numbers:
        advance_sequence_past(max(numbers.values()))
    return _FormulaFastCache(values, numbers)


class _FormulaFastCache(dict):
    """Core's memo values with the actual store number of each insertion.

    A helper may number a return without memoizing it, even reusing an array
    already in the memo. Only bracket assignment commits its new date. Values
    have the same ownership as Core's dictionary; extra state holds numbers
    and a weak owner only. Native clones/drops reset this cache to an empty dict.
    """

    def __init__(self, values=(), numbers=None):
        super().__init__(values)
        self._store_numbers = dict(numbers or {})
        self._owner = None

    def __setitem__(self, key, array):
        # Reassigning the same returned object without another formula store
        # does not change its date (some calculation backends do this twice).
        number = self._store_numbers.get(key) if self.get(key) is array else None
        super().__setitem__(key, array)
        if number is None:
            self._store_numbers.pop(key, None)
        simulation = None if self._owner is None else self._owner()
        if simulation is None:
            return
        name, requested = key
        requested = None if requested is None else to_period(requested)
        pending = _pending_fast_returns.get(simulation, {})
        entry = pending.pop((name, requested, id(array)), None)
        if entry is not None and entry[1]() is array:
            self._store_numbers[key] = entry[0]

    def __delitem__(self, key):
        super().__delitem__(key)
        self._store_numbers.pop(key, None)

    def pop(self, key, *default):
        self._store_numbers.pop(key, None)
        return super().pop(key, *default)

    def popitem(self):
        key, array = super().popitem()
        self._store_numbers.pop(key, None)
        return key, array

    def clear(self):
        super().clear()
        self._store_numbers.clear()

    def update(self, *args, **kwargs):
        for key, array in dict(*args, **kwargs).items():
            self[key] = array

    def setdefault(self, key, default=None):
        if key not in self:
            self[key] = default
        return self[key]

    def __ior__(self, other):
        self.update(other)
        return self

    def __reduce__(self):
        # Weak ownership/pending state is ephemeral. Preserve memo dates with
        # the values, so pickle remains usable and a restored memo can refresh.
        return _restore_formula_fast_cache, (dict(self), self._store_numbers)


def _derived_cached_returns(simulation):
    """Remember formula returns without retaining an old dataset.

    Core's dataset rebuild detaches holders but leaves their fast-cache
    returns. Weak references and sequence numbers let the bounded refresh
    remove those returns after a source write, without retaining populations
    or using detached holders to modify the new input registry.
    """
    fast_cache = getattr(simulation, "_fast_cache", {})
    if not fast_cache:
        return {}
    holders = {
        holder.variable.name: holder
        for population in simulation.populations.values()
        for holder in population._holders.values()
    }

    def has_source(holder, period, branches):
        return holder is not None and any(
            storage is not None
            and storage.has(period, branch)
            and not storage.is_derived(period, branch)
            for branch in branches
            for storage in (holder._memory_storage, holder._disk_storage)
        )

    entries = {}
    for key, array in fast_cache.items():
        name, requested = key
        holder = holders.get(name)
        if holder is None:
            continue
        period = holder._storage_period(requested)
        if name in _REPORTED_COMPONENTS and not holder.variable.is_neutralized:
            branches = _branches(simulation)
            # A read-time explicit/public source can shadow a physical
            # reported cache. Such a returned input is not a derived array.
            if has_source(holder, period, branches):
                continue
            exact_only = period.unit == "year" and period.size > 1
            explicit_before = any(
                (known == period if exact_only else known.start <= period.start)
                and has_source(holder, known, branches)
                for known in _physical_periods(holder)
            )
            if not explicit_before and has_source(
                holders.get(name.removesuffix("_reported")),
                period,
                _source_branches(simulation),
            ):
                continue
        branch = holder._branch_storing(period, simulation.branch_name)
        if branch is None:
            # StoreHistory remembers the first store, not the store which
            # produced this return. Skipped-storage formula returns need their
            # own number, captured by _cache_result/_record_store below.
            number = getattr(fast_cache, "_store_numbers", {}).get(key)
            # Intended fail-safe (refresh-scope addendum): Core's two memo
            # insertion paths return supplied inputs only when physically
            # stored. After the source-view exclusions above, a fast-only
            # return is therefore calculated, including defaults/carry-over.
            # An unknown date cannot establish that it predates the cutoff.
            # Keep None here so loading snapshots also retain this witness;
            # _purge_derived_arrays still does nothing without a cutoff.
            entries[key] = (number, ref(array))
            continue
        if holder._memory_storage.has(period, branch):
            storage = holder._memory_storage
            storage_key = f"{branch}:{period}"
        else:
            storage = holder._disk_storage
            storage_key = f"{branch}_{period}"
        if storage.is_derived(period, branch):
            number = storage._sequence_numbers.get(storage_key)
            if number is not None:
                # Do not read disk arrays: decoding produces a new object.
                # The fast-cache return already has the selected slot's
                # derivation/sequence metadata; retain only a weak reference.
                entries[key] = (number, ref(array))
    return entries


def _purge_derived_arrays(simulation, public, period):
    """Drop only derived arrays Core numbers as possibly dependent.

    Refresh-scope ruling (2026-10-26), rules 1–4: use the earliest dependency
    of either source name, retain raw values and supplied inputs, and do
    nothing without a dependency record. Core's general _drop_computed also
    removes unregistered nonderived seeds, so it cannot serve this adapter.
    """
    history = simulation._get_store_history()
    dependencies = [
        since
        for name in (public, f"{public}_reported")
        if (since := history.earliest_dependency(name, to_period(period))) is not None
    ]
    if not dependencies:
        return 0
    since = min(dependencies)
    # Collect before physical deletion changes the holders' slot metadata.
    cached_returns = _derived_cached_returns(simulation)
    dropped = 0
    for population in simulation.populations.values():
        for holder in population._holders.values():
            for tier, storage in (
                ("memory", holder._memory_storage),
                ("disk", holder._disk_storage),
            ):
                if storage is None:
                    continue
                for branch, period in tuple(storage.get_known_branch_periods()):
                    key = (
                        f"{branch}:{period}"
                        if tier == "memory"
                        else f"{branch}_{period}"
                    )
                    number = storage._sequence_numbers.get(key)
                    if (
                        storage.is_derived(period, branch)
                        and number is not None
                        and number >= since
                    ):
                        _delete_exact(holder, period, branch, tier=tier)
                        dropped += 1
    for owner, entries in (
        (simulation, cached_returns),
        *_loading_social_security_cache_entries.get(),
    ):
        if owner is not simulation:
            continue
        for key, (number, reference) in tuple(entries.items()):
            if number is None or number >= since:
                array = reference()
                if array is not None and simulation._fast_cache.get(key) is array:
                    # A formula return can outlive its holder, or
                    # Core can skip holder storage while memoizing the return.
                    simulation._fast_cache.pop(key)
                    dropped += 1
                entries.pop(key)
    if not dropped:
        return 0
    # _delete_exact uses Holder._evict_fast_cache per removed key. Also drop
    # cached returns whose holders do not keep arrays (e.g. cache blacklist),
    # just as Core's _drop_computed does, but only after an actual deletion.
    simulation._fast_cache = {}
    from policyengine_core.simulations.simulation import (
        _calculation_frames,
        _taint_waiting_frames,
    )

    simulation._input_epoch += 1
    frames = _calculation_frames.get()
    if not frames:
        _taint_waiting_frames(simulation)
    for frame in frames:
        frame.drop_epochs.setdefault(simulation, set()).add(simulation._input_epoch)
    # Do not prune history: raw seeds and their readers can remain, unlike
    # after Core's broader _drop_computed. Their dependency records still hold.
    return dropped


def install_social_security_input_compatibility():
    import inspect
    from types import FunctionType

    from policyengine_core.holders import Holder
    from policyengine_core.holders import helpers
    from policyengine_core.simulations import Simulation as CoreSimulation
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.tools import simulation_dumper

    if getattr(Holder.get_array, "_social_security_readtime", False):
        # importlib.reload replaces this module's globals while the installed
        # wrappers remain on Core classes. Recover their physical originals.
        _PHYSICAL.update(Holder.get_array._social_security_physical)
        return
    if getattr(Holder._set, "_social_security_compatibility", False):
        raise RuntimeError(
            "Replace eager compatibility before installing read-time hooks"
        )

    _PHYSICAL.update(
        set=Holder._set,
        get_array=Holder.get_array,
        get_known_periods=Holder.get_known_periods,
        get_input_periods=Holder.get_input_periods,
        recorded_periods=CoreSimulation._get_set_input_periods,
        recorded_array=CoreSimulation._get_recorded_input_array,
        calculate=CoreSimulation._calculate,
        cache_result=CoreSimulation._cache_result,
        delete_arrays=CoreSimulation.delete_arrays,
        record_store=Holder._record_store,
        stored_input=helpers.get_stored_input,
    )

    @wraps(_PHYSICAL["record_store"])
    def record_store(holder, period, sequence_number):
        result = _PHYSICAL["record_store"](holder, period, sequence_number)
        capture = _cache_store_number.get()
        if (
            capture is not None
            and capture[0]() is holder
            and capture[1] == holder._storage_period(period)
        ):
            capture[2].append(sequence_number)
        return result

    Holder._record_store = record_store

    @wraps(_PHYSICAL["cache_result"])
    def cache_result(simulation, holder, array, period, input_state):
        if not _enabled(simulation) or not (
            holder._do_not_store
            or (
                simulation.opt_out_cache
                and simulation.tax_benefit_system.cache_blacklist
                and holder.variable.name
                in simulation.tax_benefit_system.cache_blacklist
            )
        ):
            return _PHYSICAL["cache_result"](
                simulation, holder, array, period, input_state
            )
        stored_period = holder._storage_period(period)
        numbers = []
        token = _cache_store_number.set((ref(holder), stored_period, numbers))
        try:
            result = _PHYSICAL["cache_result"](
                simulation, holder, array, period, input_state
            )
        finally:
            _cache_store_number.reset(token)
        # _cache_result can instead return a newly supplied input. With no
        # formula store there is no number and no derived-return witness.
        if (
            numbers
            and holder._branch_storing(stored_period, simulation.branch_name) is None
        ):
            cache = simulation._fast_cache
            if not isinstance(cache, _FormulaFastCache):
                cache = _FormulaFastCache(cache, getattr(cache, "_store_numbers", {}))
                simulation._fast_cache = cache
            cache._owner = ref(simulation)
            requested = None if period is None else to_period(period)
            _remember_weak_return(
                _pending_fast_returns.setdefault(simulation, {}),
                (holder.variable.name, requested, id(result)),
                numbers[-1],
                result,
            )
        return result

    CoreSimulation._cache_result = cache_result

    @wraps(_PHYSICAL["delete_arrays"])
    def delete_arrays(simulation, variable, period=None):
        if period is not None or not _enabled(simulation):
            return _PHYSICAL["delete_arrays"](simulation, variable, period)
        # Core's bulk delete replaces the memo dictionary while retaining
        # other variables' arrays. Preserve each surviving return's actual
        # date, rather than redating it from StoreHistory's first store.
        # The snapshot adds only numbers and weak array references.
        entries = {
            key: (number, ref(simulation._fast_cache[key]))
            for key, number in getattr(
                simulation._fast_cache, "_store_numbers", {}
            ).items()
            if key in simulation._fast_cache
        }
        try:
            return _PHYSICAL["delete_arrays"](simulation, variable, period)
        finally:
            cache = simulation._fast_cache
            numbers = {
                key: number
                for key, (number, reference) in entries.items()
                if reference() is not None and cache.get(key) is reference()
            }
            cache = _FormulaFastCache(cache, numbers)
            cache._owner = ref(simulation)
            simulation._fast_cache = cache

    CoreSimulation.delete_arrays = delete_arrays

    @wraps(_PHYSICAL["stored_input"])
    def get_stored_input(holder, period, branch_name):
        value = _PHYSICAL["stored_input"](holder, period, branch_name)
        if (
            value is None
            and holder.variable.name in SOCIAL_SECURITY_COMPONENTS
            and _enabled(holder.simulation)
        ):
            # Core's divide/dispatch helpers must count an initial input even
            # after routing hides it from public formula reads. Match Core's
            # exact input branch and supplied-input tier checks; raw seeds and
            # formula caches do not reserve a helper's subperiod allocation.
            source = _physical_value(
                holder,
                period,
                (f"{_SOURCE_BRANCH}{branch_name}",),
                registered_only=True,
            )
            if source is not None:
                return source.array
        return value

    helpers.get_stored_input = get_stored_input

    @wraps(_PHYSICAL["get_array"])
    def get_array(holder, period, branch_name="default"):
        simulation, name = holder.simulation, holder.variable.name
        if (
            name not in _REPORTED_COMPONENTS
            or not _enabled(simulation)
            or holder.variable.is_neutralized
        ):
            return _PHYSICAL["get_array"](holder, period, branch_name)
        value, fallback = _effective_value(simulation, name, period, branch_name)
        if value is not None:
            if fallback:
                simulation._get_store_history().record_derived(
                    name.removesuffix("_reported"), next_sequence_number()
                )
            return value.array
        return _PHYSICAL["get_array"](holder, period, branch_name)

    get_array._social_security_readtime = True
    get_array._social_security_physical = dict(_PHYSICAL)
    Holder.get_array = get_array

    @wraps(_PHYSICAL["get_known_periods"])
    def get_known_periods(holder, branch_name=None):
        branch_kwargs = {} if branch_name is None else {"branch_name": branch_name}
        values = _PHYSICAL["get_known_periods"](holder, **branch_kwargs)
        if holder.variable.name in _REPORTED_COMPONENTS and _enabled(holder.simulation):
            if _allow_fallback(
                holder.simulation, holder.variable.name, **branch_kwargs
            ):
                values = [
                    *values,
                    *(
                        period
                        for period in _public_periods(
                            holder.simulation,
                            holder.variable.name.removesuffix("_reported"),
                            **branch_kwargs,
                        )
                        if _effective_value(
                            holder.simulation,
                            holder.variable.name,
                            period,
                            **branch_kwargs,
                        )[0]
                        is not None
                    ),
                ]
        return list(dict.fromkeys(values))

    Holder.get_known_periods = get_known_periods

    @wraps(_PHYSICAL["get_input_periods"])
    def get_input_periods(holder, branch_name="default"):
        simulation, name = holder.simulation, holder.variable.name
        if name not in _REPORTED_COMPONENTS or not _enabled(simulation):
            return _PHYSICAL["get_input_periods"](holder, branch_name)
        periods = _explicit_periods(simulation, name, branch_name)
        if _allow_fallback(simulation, name, branch_name=branch_name):
            periods |= _public_periods(
                simulation, name.removesuffix("_reported"), branch_name
            )
        return [
            period
            for period in periods
            if _effective_value(simulation, name, period, branch_name)[0] is not None
        ]

    Holder.get_input_periods = get_input_periods

    @wraps(_PHYSICAL["calculate"])
    def calculate(simulation, name, period=None):
        if (
            name not in _REPORTED_COMPONENTS
            or not _enabled(simulation)
            or period is None
        ):
            return _PHYSICAL["calculate"](simulation, name, period)
        token = _reported_request.set(
            (simulation, name, not _explicit_before(simulation, name, period))
        )
        try:
            return _PHYSICAL["calculate"](simulation, name, period)
        finally:
            _reported_request.reset(token)

    CoreSimulation._calculate = calculate

    @wraps(_PHYSICAL["recorded_periods"])
    def recorded_periods(simulation, name):
        periods = set(_PHYSICAL["recorded_periods"](simulation, name))
        if name in _REPORTED_COMPONENTS and _enabled(simulation):
            periods |= _public_periods(
                simulation, name.removesuffix("_reported"), registered_only=True
            )
            periods = {
                period
                for period in periods
                if _effective_value(simulation, name, period, registered_only=True)[0]
                is not None
            }
        return sorted(periods, key=str)

    CoreSimulation._get_set_input_periods = recorded_periods

    @wraps(_PHYSICAL["recorded_array"])
    def recorded_array(simulation, name, period):
        if name not in _REPORTED_COMPONENTS or not _enabled(simulation):
            return _PHYSICAL["recorded_array"](simulation, name, period)
        value, _ = _effective_value(simulation, name, period, registered_only=True)
        return None if value is None else value.array

    CoreSimulation._get_recorded_input_array = recorded_array

    @wraps(_PHYSICAL["set"])
    def store(
        holder,
        period,
        value,
        branch_name="default",
        validate_nan=False,
        derived=False,
        is_input=None,
        sequence_number=None,
    ):
        simulation, name = holder.simulation, holder.variable.name
        tracked = (
            not derived
            and name in (*SOCIAL_SECURITY_COMPONENTS, *_REPORTED_COMPONENTS)
            and _enabled(simulation)
        )
        if tracked:
            public = name.removesuffix("_reported")
            # Holder.set_input keeps Core's own branch dependency drop. A
            # low-level _set has no such Core drop and must retain raw seeds.
            _purge_derived_arrays(simulation, public, period)
        result = _PHYSICAL["set"](
            holder,
            period,
            value,
            branch_name,
            validate_nan=validate_nan,
            derived=derived,
            is_input=is_input,
            sequence_number=sequence_number,
        )
        if tracked:
            contexts = getattr(simulation, "_user_input_contexts", ())
            registered = bool(contexts) if is_input is None else is_input
            effective_branch = (
                contexts[-1]
                if registered and contexts and branch_name == "default"
                else branch_name
            )
            if name in SOCIAL_SECURITY_COMPONENTS:
                reported_holder = _holder(simulation, f"{name}_reported")
                if reported_holder is not None:
                    # Defensive for calculation backends that memoize exact
                    # source reads. Evict only this changed view, as Core
                    # does for the written holder's own memo.
                    reported_holder._evict_fast_cache(
                        holder._storage_period(period), effective_branch
                    )
            writes = _initial_social_security_writes.get()
            if name in SOCIAL_SECURITY_COMPONENTS and registered and writes is not None:
                writes.setdefault(simulation, set()).add(
                    (name, effective_branch, holder._storage_period(period))
                )
            elif name in SOCIAL_SECURITY_COMPONENTS:
                # One logical public slot has one latest value. Replacing a
                # source on this same branch retires its initial-routing
                # copy; an inherited source on another branch remains a
                # separate parent input, as ordinary Core fallback requires.
                _delete_exact(
                    holder,
                    holder._storage_period(period),
                    f"{_SOURCE_BRANCH}{effective_branch}",
                )
            _refresh_input_variables(simulation)
        return result

    Holder._set = store

    def wrap_loading(original, *, dataset=False):
        @wraps(original)
        def load(first, *args, **kwargs):
            system = (
                first.tax_benefit_system
                if dataset
                else args[0]
                if args
                else kwargs["tax_benefit_system"]
            )
            if not getattr(system, "_social_security_input_compatibility", False):
                return original(first, *args, **kwargs)
            metadata = None
            from_dataset = False
            if dataset:
                rebuilding = _subsampling_social_security_sources.get()
                if (
                    getattr(first, "baseline", None) is not None
                    or is_attached_baseline_arm(first)
                ) and (rebuilding is None or rebuilding[0] is not first):
                    raise ValueError(
                        "Cannot replace the dataset of either arm of a paired "
                        "simulation. Build a new simulation with the replacement dataset."
                    )
            else:
                input_dict = args[1] if len(args) > 1 else kwargs["input_dict"]
                metadata = input_dict.get(_PROVENANCE)
                from_dataset = _dataset_mark(input_dict, "The situation")
                if _PROVENANCE in input_dict or _DATASET_INPUTS in input_dict:
                    input_dict = {
                        k: v
                        for k, v in input_dict.items()
                        if k not in (_PROVENANCE, _DATASET_INPUTS)
                    }
                    if len(args) > 1:
                        args = (args[0], input_dict, *args[2:])
                    else:
                        kwargs = {**kwargs, "input_dict": input_dict}
                # Core builds the arm afterward, so only an overwrite can
                # already be part of a pair here.
                overwritten = kwargs.get("simulation")
                if overwritten is None and len(args) > 2:
                    overwritten = args[2]
                if (
                    overwritten is not None
                    and (
                        getattr(overwritten, "baseline", None) is not None
                        or is_attached_baseline_arm(overwritten)
                    )
                    and (from_dataset or holds_dataset_inputs(overwritten))
                ):
                    raise ValueError(
                        "A replacement involving dataset inputs does not yet "
                        "overwrite a simulation that holds a baseline arm "
                        "or is that attached arm. "
                        "Build a new simulation from the situation without "
                        "reform=, or overwrite one built without reform=. "
                        "See PolicyEngine/policyengine-us#11284."
                    )
            outermost = not _initial_social_security_ingress.get()
            token = _initial_social_security_ingress.set(True)
            writes = _initial_social_security_writes.get()
            if writes is None:
                writes = {}
            writes_token = _initial_social_security_writes.set(writes)
            cache_entries_token = _loading_social_security_cache_entries.set(
                (
                    *_loading_social_security_cache_entries.get(),
                    (first, _derived_cached_returns(first)),
                )
                if dataset
                else _loading_social_security_cache_entries.get()
            )
            result = None
            try:
                result = original(first, *args, **kwargs)
                if not dataset:
                    # Set the situation's mark, true or false, so a builder
                    # that overwrites an existing simulation replaces its
                    # mark too. build_from_dict calls build_from_entities or
                    # build_from_variables with the mark already stripped, and
                    # this runs after they return, so the outermost call's
                    # value wins. Inside core's __init__ the builder runs
                    # before core builds a reform's baseline arm, which clones
                    # this simulation and so keeps the mark too.
                    # ``system._rebuild_baseline_branch`` then refuses a marked
                    # simulation with an arm.
                    setattr(result, _DATASET_INPUTS_ATTRIBUTE, from_dataset)
                return result
            finally:
                _initial_social_security_writes.reset(writes_token)
                _initial_social_security_ingress.reset(token)
                try:
                    if outermost:
                        targets = dict(writes)
                        target = first if dataset else result
                        if target is None and not dataset:
                            target = kwargs.get("simulation")
                            if target is None and len(args) > 2:
                                target = args[2]
                        if target is not None:
                            targets.setdefault(target, set())
                        for target, loaded in targets.items():
                            # During routing, projected twins temporarily retain
                            # any both-name public final overrides. Conversion
                            # then replaces those projection arrays with the
                            # independently serialized public source data.
                            migrate_social_security_inputs(
                                target, loaded_public_inputs=loaded
                            )
                            rebuilding = _subsampling_social_security_sources.get()
                            if (
                                dataset
                                and rebuilding is not None
                                and rebuilding[0] is target
                            ):
                                metadata = _select_subsample_sources(
                                    target, rebuilding[1], rebuilding[2]
                                )
                            _restore_automatic_reported_metadata(target, metadata)
                finally:
                    _loading_social_security_cache_entries.reset(cache_entries_token)

        return load

    CoreSimulation.build_from_dataset = wrap_loading(
        CoreSimulation.build_from_dataset, dataset=True
    )
    for name in ("build_from_dict", "build_from_entities", "build_from_variables"):
        setattr(SimulationBuilder, name, wrap_loading(getattr(SimulationBuilder, name)))

    original_subsample = CoreSimulation.subsample

    @wraps(original_subsample)
    def subsample(simulation, *args, **kwargs):
        if not _enabled(simulation):
            return original_subsample(simulation, *args, **kwargs)
        token = _subsampling_social_security_sources.set(
            (
                simulation,
                _automatic_reported_metadata(simulation),
                tuple(simulation.persons.ids),
            )
        )
        try:
            return original_subsample(simulation, *args, **kwargs)
        finally:
            _subsampling_social_security_sources.reset(token)

    CoreSimulation.subsample = subsample

    original_extract = CoreSimulation.extract_person

    @wraps(original_extract)
    def extract_person(simulation, index=0, exclude_entities=("state",)):
        payload = original_extract(simulation, index, exclude_entities)
        if not _enabled(simulation):
            return payload
        people = payload.get(simulation.persons.entity.plural, {})
        indices = []
        exported = set()
        for person_name, person in people.items():
            person_index = (
                int(person_name.removeprefix(f"{simulation.persons.entity.key}_")) - 1
            )
            indices.append(person_index)
            for name in (*SOCIAL_SECURITY_COMPONENTS, *_REPORTED_COMPONENTS):
                values = {
                    str(period): float(array[person_index])
                    for period in simulation._get_set_input_periods(name)
                    if (array := simulation._get_recorded_input_array(name, period))
                    is not None
                }
                if values:
                    person[name] = values
                    exported.update((name, period) for period in values)
                else:
                    person.pop(name, None)
        metadata = _automatic_reported_metadata(
            simulation, exported_periods=exported, person_indices=indices
        )
        if metadata is not None:
            payload[_PROVENANCE] = metadata
        if holds_dataset_inputs(simulation):
            payload[_DATASET_INPUTS] = True
        return payload

    CoreSimulation.extract_person = extract_person

    def refuse_reform_dump(simulation):
        if (
            _enabled(simulation)
            and holds_dataset_inputs(simulation)
            and simulation.baseline is not None
        ):
            raise ValueError(
                "dump_simulation does not yet dump a reform simulation whose "
                "inputs came from a dataset. Dump simulation.baseline, or the "
                "dataset simulation built without reform=. "
                "See PolicyEngine/policyengine-us#11284."
            )

    original_dump_simulation = simulation_dumper.dump_simulation

    # Replacing the module attribute cannot protect a function imported by
    # name before US installs these hooks. Core has no entry-point preflight
    # hook and creates directories before it calls _dump_entity. Keep the
    # actual Core function's identity, but dispatch its calls through the
    # same guard before running a copy of the original function body. Scope
    # this to Core's known Python function shape, not arbitrary wrappers.
    core_dump = inspect.unwrap(original_dump_simulation)
    if (
        isinstance(core_dump, FunctionType)
        and core_dump.__globals__ is vars(simulation_dumper)
        and core_dump.__closure__ is None
        and tuple(inspect.signature(core_dump).parameters)
        == ("simulation", "directory")
        and all(
            parameter.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD
            for parameter in inspect.signature(core_dump).parameters.values()
        )
    ):
        physical_dump = FunctionType(
            core_dump.__code__,
            core_dump.__globals__,
            core_dump.__name__,
            core_dump.__defaults__,
        )
        physical_dump.__kwdefaults__ = core_dump.__kwdefaults__

        def guarded_core_dump(simulation, directory):
            refuse_reform_dump(simulation)
            return physical_dump(simulation, directory)

        def dispatch_core_dump(simulation, directory):
            # With its code installed below, globals() is Core's dumper
            # namespace, not this module's. Do not patch filesystem APIs.
            return globals()["_policyengine_us_guarded_dump"](simulation, directory)

        simulation_dumper._policyengine_us_guarded_dump = guarded_core_dump
        core_dump.__code__ = dispatch_core_dump.__code__

    @wraps(original_dump_simulation)
    def dump_simulation(simulation, directory):
        refuse_reform_dump(simulation)
        return original_dump_simulation(simulation, directory)

    simulation_dumper.dump_simulation = dump_simulation
    original_dump_entity = simulation_dumper._dump_entity

    @wraps(original_dump_entity)
    def dump_entity(population, directory):
        # Last defense for dump paths other than Core's supported entry point.
        refuse_reform_dump(population.simulation)
        return original_dump_entity(population, directory)

    simulation_dumper._dump_entity = dump_entity

    original_dump = simulation_dumper._dump_holder

    @wraps(original_dump)
    def dump_holder(holder, directory):
        result = original_dump(holder, directory)
        if not _enabled(holder.simulation):
            return result
        mark_path = Path(directory) / "__entities__" / _DUMP_MARK_FILE
        if holds_dataset_inputs(holder.simulation) and not mark_path.exists():
            # Core makes __entities__ before it dumps any holder.
            mark_path.write_text(json.dumps(True))
        if holder.variable.name in (*SOCIAL_SECURITY_COMPONENTS, *_REPORTED_COMPONENTS):
            # A virtual source need not have a physically visible array.
            # Core creates the directory before discovering that; leave no
            # empty holder folder for its restore parser to misinterpret.
            storage_path = Path(directory) / holder.variable.name
            if storage_path.exists() and not any(storage_path.iterdir()):
                storage_path.rmdir()
        if holder.variable.name in SOCIAL_SECURITY_COMPONENTS:
            metadata = _automatic_reported_metadata(holder.simulation, include_raw=True)
            if metadata is not None:
                # Core enumerates every root entry as a variable to restore.
                # Keep source data inside a valid holder directory, including
                # when all this holder's actual inputs use hidden branches.
                storage_path = Path(directory) / holder.variable.name
                storage_path.mkdir(exist_ok=True)
                (storage_path / _SOURCE_DATA_FILE).write_text(json.dumps(metadata))
        return result

    simulation_dumper._dump_holder = dump_holder
    original_restore = simulation_dumper._restore_holder

    @wraps(original_restore)
    def restore_holder(
        simulation, variable, directory, inputs=False, calculated_number=None
    ):
        if not _enabled(simulation):
            return original_restore(
                simulation, variable, directory, inputs, calculated_number
            )
        mark_path = Path(directory) / "__entities__" / _DUMP_MARK_FILE
        if mark_path.exists() and _dataset_mark(
            {_DATASET_INPUTS: json.loads(mark_path.read_text())}, str(mark_path)
        ):
            setattr(simulation, _DATASET_INPUTS_ATTRIBUTE, True)
        if not inputs and not getattr(
            simulation, "_social_security_source_data_restored", False
        ):
            source_path = next(
                (
                    path
                    for name in SOCIAL_SECURITY_COMPONENTS
                    if (path := Path(directory) / name / _SOURCE_DATA_FILE).exists()
                ),
                None,
            )
            if source_path is not None:
                _restore_automatic_reported_metadata(
                    simulation, json.loads(source_path.read_text()), dumped=True
                )
            else:
                for name in _REPORTED_COMPONENTS:
                    path = Path(directory) / name / _LEGACY_DUMP_FILE
                    if path.exists():
                        _restore_automatic_reported_metadata(
                            simulation, json.loads(path.read_text()), dumped=True
                        )
                migrate_social_security_inputs(simulation)
            simulation._social_security_source_data_restored = True
        token = _initial_social_security_ingress.set(True)
        try:
            return original_restore(
                simulation, variable, directory, inputs, calculated_number
            )
        finally:
            _initial_social_security_ingress.reset(token)

    simulation_dumper._restore_holder = restore_holder

    # Core's physical replay/drop/clone methods require no automatic-stamp
    # adapter: the independent public source is a genuine registered input.
    # The complete snapshot entry points below keep their established shape.
    from policyengine_us.tools.social_security_periods import (
        install_social_security_period_compatibility,
    )

    install_social_security_period_compatibility()
    _install_stage1_check(CoreSimulation)


def _install_stage1_check(CoreSimulation):
    """With the data-year projection's switch on, check its input contract as
    a watched variable is calculated (``check_stage1_contract``). Installed
    outside the compound-period rule, so a request for several years is
    checked as requested. For any variable whose formula reads the switch, a
    switch that changes value on a day other than January 1, in a calendar
    year the request covers, is refused first, whatever its value at the
    request's start (``_check_or_pass``). The call reaches the wrapper
    beneath exactly as made; one it would not bind is passed on unchecked,
    once the binder's error is handled, so the wrapper's own error leaves
    alone. With the switch off at every date this is a bind and a read of
    the switch's dates, and nothing of the name or period is read; nor is
    anything but a genuine core simulation (``_examined``)."""
    inner = CoreSimulation._calculate

    @wraps(inner)
    def calculate(*args, **kwargs):
        try:
            bound = _as_calculate_binds(*args, **kwargs)
        except TypeError:
            bound = None
        if bound is not None:
            examined = _examined(CoreSimulation, *bound)
            if examined is not None and _check_or_pass(bound[0], *examined):
                from policyengine_us.tools.social_security.data_year_projection import (
                    check_stage1_contract,
                )

                check_stage1_contract(bound[0], examined[1], arrays=False)
        return inner(*args, **kwargs)

    CoreSimulation._calculate = calculate
    for method, divide in (("calculate_divide", True), ("calculate_add", False)):
        setattr(
            CoreSimulation,
            method,
            _check_as_asked(getattr(CoreSimulation, method), divide, CoreSimulation),
        )


def _examined(core, simulation, name, period):
    """``(variable, period)`` for a call the hook examines, or None: the name
    of the variable core calculates for ``name`` where its formula reads the
    switch, and ``period`` rebuilt from plain copies (``plain_period``).

    The hook reads only a genuine core simulation, an instance of ``core``
    (core's ``Simulation``) by its type, and nothing of ``name`` or
    ``period`` unless the switch is on at some date (``switch_ever_on``), so
    with it off at every date a call reaches the method beneath as made,
    whatever its name and period do. The variable is then found once, by core's
    own lookup (``get_variable``), and only its own name is compared with
    the variables that read the switch, so the hook reads a name as core
    does wherever that lookup gives the same answer twice. A name that
    lookup cannot take, and a period without a first day to copy, go to core
    unexamined: core answers them, or raises its own error, as on main."""
    if (
        not issubclass(type(simulation), core)
        or period is None
        or not _enabled(simulation)
        # A loader routes public amounts to their source after storing
        # them; nothing is checked until they have moved.
        or _initial_social_security_writes.get() is not None
        or not switch_ever_on(simulation)
    ):
        return None
    try:
        variable = simulation.tax_benefit_system.get_variable(name)
    except Exception:
        return None
    found = getattr(variable, "name", None)
    if type(found) is not str or found not in STAGE1_SWITCH_READERS:
        return None
    period = plain_period(period)
    return None if period is None else (found, period)


def _on_at_start(simulation, period):
    """The switch on the first day of ``period``, a plain copy, read as the
    formulas read it (``projection_on``): a tree without the switch, a lookup
    core refuses with ``ParameterNotFoundError``, and a period whose first
    day no date can hold read as off. Where the read raises anything else,
    the switch is off if none of its values dated on or before that day is
    on, and otherwise the read's error leaves, as an error the hook meets
    with the switch on does."""
    try:
        return projection_on_at_start(simulation, period)
    except Exception:
        start = period.start
        if switch_ever_on(
            simulation, by=f"{start.year:04d}-{start.month:02d}-{start.day:02d}"
        ):
            raise
        return False


def _check_or_pass(simulation, name, period):
    """The hook's switch-date check of a request for ``name``, a variable
    whose formula reads the switch, over ``period``, a plain copy: a switch
    that changes value on a day other than January 1, in a calendar year the
    period covers, raises ``Stage1InputError``. Returns whether the
    contract's own checks run next: for a watched name with the switch on at
    the period's start.

    With the switch on at the period's start, every exception leaves, and
    the caller's checks raise as they find: one other than
    ``Stage1InputError`` is the hook's own fault. With the switch off there,
    this either raises that refusal or returns False, and the call goes to
    core as made: any other exception the switch scan raises is dropped, so
    core answers, or raises its own error, as on main. The refusal itself
    only formats the day the scan returns."""
    watched = name in STAGE1_WATCHED
    on = watched and _on_at_start(simulation, period)
    try:
        change = switch_change_after_january_1(simulation, period)
    except Exception:
        if on or (not watched and _on_at_start(simulation, period)):
            raise
        return False
    if change is not None:
        from policyengine_us.tools.social_security.data_year_projection import (
            refuse_switch_change,
        )

        refuse_switch_change(change)
    return on


def _as_calculate_binds(simulation, variable_name, period=None):
    """The arguments of a call to ``_calculate``, bound as the wrapper the
    hook wraps (the compound-period rule's) binds them, or its own
    ``TypeError``."""
    return simulation, variable_name, period


def _as_core_binds(self, variable_name, period=None, decode_enums=False):
    """The arguments of a call to ``calculate_divide`` or ``calculate_add``,
    bound as core's signature binds them, or core's own ``TypeError``."""
    return self, variable_name, period


def _check_as_asked(inner, divide, core):
    """Wrap ``calculate_divide`` (``divide``) or ``calculate_add``, which can
    turn the period asked for into calendar years before ``_calculate`` sees
    it, so the switch-date scan covers every calendar year the period as
    asked touches, and, with the switch on at its start, a watched name
    accepts only the calendar shapes ``check_option_request`` lists
    (``_check_or_pass``). The call reaches core exactly as made; one core
    would not bind is passed on unchecked, once the binder's error is
    handled, so core's own error leaves alone. With the switch off at every
    date this is a bind and a read of the switch's dates, and nothing of the
    name or period is read; nor is anything but a genuine instance of
    ``core``, core's ``Simulation`` (``_examined``)."""

    @wraps(inner)
    def option(*args, **kwargs):
        try:
            bound = _as_core_binds(*args, **kwargs)
        except TypeError:
            bound = None
        if bound is not None:
            examined = _examined(core, *bound)
            if examined is not None and _check_or_pass(bound[0], *examined):
                from policyengine_us.tools.social_security.data_year_projection import (
                    check_option_request,
                )

                check_option_request(examined[1], divide=divide)
        return inner(*args, **kwargs)

    return option


def export_source_inputs(simulation):
    """Export all registered source periods and final overrides, and mark a
    snapshot of a simulation whose inputs came from a dataset.

    Raise ``ValueError`` for such a simulation when it has a baseline arm:
    a reform simulation over a dataset, its branches and its subsamples.
    The arm itself, whose own ``baseline`` is None, exports, as does a
    simulation with no arm.
    """
    if holds_dataset_inputs(simulation) and simulation.baseline is not None:
        raise ValueError(
            "export_source_inputs does not yet snapshot a reform simulation "
            "whose inputs came from a dataset. Export simulation.baseline, or "
            "the dataset simulation built without reform=. "
            "See PolicyEngine/policyengine-us#11284."
        )
    marked = holds_dataset_inputs(simulation)
    names = {
        key: [str(name) for name in population.ids]
        for key, population in simulation.populations.items()
    }
    sources = {}
    for key, population in simulation.populations.items():
        entity = population.entity
        sources[entity.plural] = {name: {} for name in names[key]}
        if not entity.is_person:
            for person_index, group_index in enumerate(population.members_entity_id):
                group = sources[entity.plural][names[key][int(group_index)]]
                group.setdefault("members", []).append(names["person"][person_index])
    overrides = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        for period in simulation._get_set_input_periods(name):
            values = simulation._get_recorded_input_array(name, period)
            if values is None:
                continue
            if hasattr(values, "decode_to_str"):
                values = values.decode_to_str()
            if variable.is_input_variable():
                for index, entity_name in enumerate(names[variable.entity.key]):
                    source = sources[variable.entity.plural][entity_name]
                    source.setdefault(name, {})[str(period)] = values[index]
            else:
                overrides.setdefault(name, {})[str(period)] = values
    payload = {
        "version": 1,
        "sources": sources,
        "overrides": overrides,
        _PROVENANCE: _automatic_reported_metadata(simulation),
        "default_input_period": str(simulation.default_input_period),
        "default_calculation_period": str(simulation.default_calculation_period),
    }
    if marked:
        payload[_DATASET_INPUTS] = True
    return json.loads(json.dumps(payload, cls=NpEncoder))


def reload_source_inputs(payload, **simulation_kwargs):
    """Reload complete snapshots, including legacy automatic projections.

    Set the snapshot's overrides on the simulation it builds. A snapshot
    marked as a dataset's builds a simulation that reads its inputs as a
    dataset's. Built with ``reform=``, such a simulation raises ``ValueError``
    (``system._rebuild_baseline_branch``).
    """
    from policyengine_us import Simulation

    if payload.get("version") != 1:
        raise ValueError("Unsupported source-input snapshot version")
    marked = _dataset_mark(payload, "The snapshot")
    for period_name in ("default_input_period", "default_calculation_period"):
        simulation_kwargs.setdefault(period_name, payload[period_name])
    metadata = payload.get(_PROVENANCE)
    sources = payload["sources"]
    if metadata is not None:
        sources = {**sources, _PROVENANCE: metadata}
    if marked:
        # The key has the builder mark the simulation.
        sources = {**sources, _DATASET_INPUTS: True}
    simulation = Simulation(situation=sources, **simulation_kwargs)
    for name, periods in payload["overrides"].items():
        for period, values in periods.items():
            simulation.set_input(name, period, values)
    _refresh_input_variables(simulation)
    return simulation
