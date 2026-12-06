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
                    # source reads. Native Core 3.33.2/3.33.12 returns these
                    # before memo insertion. Evict only this changed view,
                    # as Core does for the written holder's own memo.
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
            if not dataset:
                input_dict = args[1] if len(args) > 1 else kwargs["input_dict"]
                metadata = input_dict.get(_PROVENANCE)
                if _PROVENANCE in input_dict:
                    input_dict = {
                        k: v for k, v in input_dict.items() if k != _PROVENANCE
                    }
                    if len(args) > 1:
                        args = (args[0], input_dict, *args[2:])
                    else:
                        kwargs = {**kwargs, "input_dict": input_dict}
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
        return payload

    CoreSimulation.extract_person = extract_person

    original_dump = simulation_dumper._dump_holder

    @wraps(original_dump)
    def dump_holder(holder, directory):
        result = original_dump(holder, directory)
        if not _enabled(holder.simulation):
            return result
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


def export_source_inputs(simulation):
    """Export all registered source periods and final overrides."""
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
    _sim_bn_exp = getattr(simulation, "branch_name", "default")
    _synth_ssdi_slots = set()
    _gen_roll_slots = set()
    # Walk from `simulation` itself and stop immediately if this simulation was
    # fork-snapshotted at `get_branch()` time so post-fork parent mutations
    # NEVER bleed into the child's export snapshot (Batch 13 R18 P1 #2).
    _synth_ssdi_slots = set()
    _gen_roll_slots = set()
    _indep_rep_slots = set()
    _runtime_rep_set_periods = set()
    _runtime_ssdi_set_periods = set()
    _cur_exp_s = simulation
    _seen_exp_s = set()
    while _cur_exp_s is not None and id(_cur_exp_s) not in _seen_exp_s:
        _seen_exp_s.add(id(_cur_exp_s))
        _cbn_e = getattr(_cur_exp_s, "branch_name", "default")
        _ms_e = getattr(_cur_exp_s, "_ltss_ssdi_monthly_phys_slots", None)
        if isinstance(_ms_e, set):
            for _mbn, _mp in _ms_e:
                if _mbn == _cbn_e:
                    _synth_ssdi_slots.add(_mp)
        _gr_e = getattr(_cur_exp_s, "_ltss_ssdi_genuine_rolling", None)
        if isinstance(_gr_e, set):
            for _gbn, _gp in _gr_e:
                if _gbn == _cbn_e:
                    _gen_roll_slots.add(_gp)
        _ss_set_e = getattr(_cur_exp_s, "_ltss_ss_set_inputs", None)
        if isinstance(_ss_set_e, set):
            for _sbn, _svn, _sp in _ss_set_e:
                if _sbn == _cbn_e and _svn == "social_security_disability_reported":
                    _indep_rep_slots.add(_sp)
                    _runtime_rep_set_periods.add(_sp)
                elif _sbn == _cbn_e and _svn == "social_security_disability":
                    _runtime_ssdi_set_periods.add(_sp)
        if getattr(_cur_exp_s, "_ltss_ssdi_fork_initialized", False):
            break
        _cur_exp_s = getattr(_cur_exp_s, "parent_branch", None) or getattr(
            _cur_exp_s, "parent", None
        )

    _ssdi_v_eval = simulation.tax_benefit_system.variables.get(
        "social_security_disability"
    )

    def _eval_ssdi_ctor_val(_raw_v):
        if _ssdi_v_eval is not None:
            return float(_ssdi_v_eval.check_set_value(_raw_v))
        return float(_raw_v)

    # Batch 13 R16/R17/R18 P1 #1-#3: Inspect constructor situation_input so:
    # (a) constructor-only monthly and annual public SSDI entries are exported
    #     per person into `sources["people"]` (preserving Person 2's annual
    #     benefit alongside Person 1's monthly benefit without 0.0 overwrites),
    # (b) constructor expressions accepted by Core (e.g. "sqrt(4000000)",
    #     "1000 + 1000") evaluate via Core's own `variable.check_set_value`,
    # (c) same-person colliding physical slots (e.g. "2026-01" followed by
    #     "2026") keep the winning last-written entry in original dict order,
    # (d) deletions of a covering year (e.g. delete_arrays("...", "2026"))
    #     suppress covered constructor monthly entries, and
    # (e) genuine constructor social_security_disability_reported entries
    #     (e.g. "year:2026-10": 12000) are preserved even after a runtime
    #     public "2026-10" SSDI override.
    _sit_ctor_winning_ssdi = {}  # person_name -> {phys_slot_str: (orig_p_str, val, is_mo)}
    _ctor_rep_by_period = {}  # period_obj -> set(person_name)
    _ctor_pub_by_period = {}  # period_obj -> set(person_name)
    _sit_exp_in = getattr(simulation, "situation_input", None)
    if not isinstance(_sit_exp_in, dict):
        _sit_exp_in = getattr(simulation, "_ltss_builder_input", None)
    if not isinstance(_sit_exp_in, dict):
        _anc_sit = getattr(simulation, "parent_branch", None) or getattr(
            simulation, "parent", None
        )
        _seen_sit = {id(simulation)}
        while _anc_sit is not None and id(_anc_sit) not in _seen_sit:
            _seen_sit.add(id(_anc_sit))
            _cand_sit = getattr(_anc_sit, "situation_input", None)
            if not isinstance(_cand_sit, dict):
                _cand_sit = getattr(_anc_sit, "_ltss_builder_input", None)
            if isinstance(_cand_sit, dict):
                _sit_exp_in = _cand_sit
                break
            _anc_sit = getattr(_anc_sit, "parent_branch", None) or getattr(
                _anc_sit, "parent", None
            )
    if isinstance(_sit_exp_in, dict) and isinstance(_sit_exp_in.get("people"), dict):
        from policyengine_core import periods as _ss_exp_periods

        for _ep_name, _ep_data in _sit_exp_in["people"].items():
            if not isinstance(_ep_data, dict):
                continue
            _rep_sp = _ep_data.get("social_security_disability_reported")
            if isinstance(_rep_sp, dict):
                for _rk, _rv in _rep_sp.items():
                    if _rv is None:
                        continue
                    try:
                        _rp = _ss_exp_periods.period(str(_rk))
                        _indep_rep_slots.add(_rp)
                        _ctor_rep_by_period.setdefault(_rp, set()).add(_ep_name)
                    except Exception:
                        pass
            _pub_sp = _ep_data.get("social_security_disability")
            if isinstance(_pub_sp, dict):
                _win_p = {}
                for _pk, _pv in _pub_sp.items():
                    if _pv is None:
                        continue
                    try:
                        _pp = _ss_exp_periods.period(str(_pk))
                    except Exception:
                        continue
                    _ev_pv = _eval_ssdi_ctor_val(_pv)
                    if _pp.unit == _ss_exp_periods.MONTH and int(_pp.size) == 1:
                        _p_syn = _ss_exp_periods.Period(
                            (_ss_exp_periods.YEAR, _pp.start, 1)
                        )
                        _ctor_pub_by_period.setdefault(_p_syn, set()).add(_ep_name)
                        # Core writes MONTH before YEAR, so a YEAR key sharing
                        # the same physical slot always wins regardless of dict
                        # key order (Batch 13 R19 P1 #1).
                        _prev_w = _win_p.get(str(_p_syn))
                        if _prev_w is None or _prev_w[2]:
                            _win_p[str(_p_syn)] = (str(_pp), _ev_pv, True, _p_syn)
                    elif _pp.unit == _ss_exp_periods.YEAR:
                        _ctor_pub_by_period.setdefault(_pp, set()).add(_ep_name)
                        _win_p[str(_pp)] = (str(_pp), _ev_pv, False, _pp)
                        if _pp.start != _pp.this_year.start or int(_pp.size) > 1:
                            _gen_roll_slots.add(_pp)
                if _win_p:
                    _sit_ctor_winning_ssdi[_ep_name] = _win_p
                    for _, _, _is_m_w, _p_syn_w in _win_p.values():
                        if _is_m_w:
                            _synth_ssdi_slots.add(_p_syn_w)
    _n_ppl_exp = len(names["person"])
    _has_partial_ctor_pub = any(
        0 < len(_p_set) < _n_ppl_exp for _p_set in _ctor_pub_by_period.values()
    )
    _use_per_person_ctor_ssdi = (
        _has_partial_ctor_pub
        or bool(_gen_roll_slots)
        or any(
            _is_m
            for _w_map in _sit_ctor_winning_ssdi.values()
            for (_, _, _is_m, _) in _w_map.values()
        )
    )
    _ctor_year_period_objs = set()
    if _sit_ctor_winning_ssdi:
        from policyengine_core import periods as _ss_exp_periods2

        for _w_map in _sit_ctor_winning_ssdi.values():
            for _phys_k, (_orig_pk, _, _is_m, _) in _w_map.items():
                if not _is_m:
                    try:
                        _ctor_year_period_objs.add(_ss_exp_periods2.period(_orig_pk))
                    except Exception:
                        pass
    if not _use_per_person_ctor_ssdi and _ctor_year_period_objs:
        _synth_ssdi_slots -= _ctor_year_period_objs
    for name, variable in simulation.tax_benefit_system.variables.items():
        for period in simulation._get_set_input_periods(name):
            # Never export synthetic physical year:YYYY-MM slots (or collided
            # constructor annual slots when another person has a monthly SSDI
            # constructor entry — those are exported per-person into `sources`
            # below so Person 2's annual benefit is never dropped or zeroed).
            if name in (
                "social_security_disability",
                "social_security_disability_reported",
            ):
                _is_synth_skip = (
                    period in _synth_ssdi_slots
                    and period not in _runtime_ssdi_set_periods
                    and (period not in _gen_roll_slots or _use_per_person_ctor_ssdi)
                    and (
                        name == "social_security_disability"
                        or period not in _indep_rep_slots
                    )
                )
                _is_ctor_yr_skip = (
                    _use_per_person_ctor_ssdi
                    and period in _ctor_year_period_objs
                    and period not in _runtime_ssdi_set_periods
                    and (
                        name == "social_security_disability"
                        or period not in _indep_rep_slots
                    )
                )
                if _is_synth_skip or _is_ctor_yr_skip:
                    continue
            values = simulation._get_recorded_input_array(name, period)
            if values is None:
                continue
            if hasattr(values, "decode_to_str"):
                values = values.decode_to_str()
            if variable.is_input_variable():
                _allowed_ctor_names = None
                if (
                    variable.entity.key == "person"
                    and isinstance(_sit_exp_in, dict)
                    and isinstance(_sit_exp_in.get("people"), dict)
                    and len(names["person"]) == len(_sit_exp_in["people"])
                    and set(names["person"]) == set(_sit_exp_in["people"].keys())
                ):
                    if (
                        name == "social_security_disability_reported"
                        and period not in _runtime_rep_set_periods
                        and period not in _runtime_ssdi_set_periods
                        and period in _ctor_rep_by_period
                    ):
                        _allowed_ctor_names = _ctor_rep_by_period[
                            period
                        ] | _ctor_pub_by_period.get(period, set())
                    elif (
                        name == "social_security_disability"
                        and period not in _runtime_ssdi_set_periods
                        and period in _ctor_pub_by_period
                    ):
                        _allowed_ctor_names = _ctor_pub_by_period[period]
                for index, entity_name in enumerate(names[variable.entity.key]):
                    if (
                        _allowed_ctor_names is not None
                        and entity_name not in _allowed_ctor_names
                    ):
                        continue
                    source = sources[variable.entity.plural][entity_name]
                    source.setdefault(name, {})[str(period)] = values[index]
            else:
                _exported_sparse_override = False
                if (
                    name == "is_child_of_tax_head"
                    and variable.entity.key == "person"
                    and isinstance(_sit_exp_in, dict)
                    and isinstance(_sit_exp_in.get("people"), dict)
                    and len(names["person"]) == len(_sit_exp_in["people"])
                    and set(names["person"]) == set(_sit_exp_in["people"].keys())
                ):
                    _icth_h = simulation.populations["person"].get_holder(name)
                    _icth_rec = getattr(_icth_h, "_ltss_set_inputs", None)
                    _icth_bns = {
                        getattr(simulation, "branch_name", "default"),
                        "default",
                    }
                    _icth_cur = simulation
                    _icth_seen = set()
                    while _icth_cur is not None and id(_icth_cur) not in _icth_seen:
                        _icth_seen.add(id(_icth_cur))
                        _icth_bns.add(getattr(_icth_cur, "branch_name", "default"))
                        _icth_cur = getattr(_icth_cur, "parent_branch", None)
                    _icth_is_rt = isinstance(_icth_rec, (set, frozenset)) and any(
                        _bn_r in _icth_bns and (_p_r == period or _p_r.contains(period))
                        for _bn_r, _p_r in _icth_rec
                    )
                    if not _icth_is_rt:
                        from policyengine_core import periods as _icth_exp_p

                        _icth_ctor_names = set()
                        for _ep_ic, _ed_ic in _sit_exp_in["people"].items():
                            if not isinstance(_ed_ic, dict):
                                continue
                            _vm_ic = _ed_ic.get(name)
                            if isinstance(_vm_ic, dict):
                                for _k_ic, _v_ic in _vm_ic.items():
                                    if _v_ic is None:
                                        continue
                                    try:
                                        if _icth_exp_p.period(str(_k_ic)).contains(
                                            period
                                        ):
                                            _icth_ctor_names.add(_ep_ic)
                                            break
                                    except Exception:
                                        pass
                            elif _vm_ic is not None:
                                _icth_ctor_names.add(_ep_ic)
                        if 0 < len(_icth_ctor_names) < len(names["person"]):
                            for index, entity_name in enumerate(names["person"]):
                                if entity_name not in _icth_ctor_names:
                                    continue
                                source = sources["people"][entity_name]
                                source.setdefault(name, {})[str(period)] = bool(
                                    values[index]
                                )
                            _exported_sparse_override = True
                if not _exported_sparse_override:
                    overrides.setdefault(name, {})[str(period)] = values
    # Re-export constructor-supplied monthly (and any coexisting constructor
    # annual/rolling-year) SSDI inputs per-person into `sources["people"]`
    # (unless covered by a deletion such as delete_arrays(..., "2026")) so
    # snapshot reload preserves single-month semantics AND other people's
    # annual benefits identically without whole-entity 0.0 overwrites.
    if (
        _use_per_person_ctor_ssdi
        and "social_security_disability" in simulation.tax_benefit_system.variables
    ):
        _ssdi_v_c = simulation.tax_benefit_system.variables[
            "social_security_disability"
        ]
        if not getattr(_ssdi_v_c, "is_neutralized", False):
            from policyengine_core import periods as _ss_del_periods

            _del_ssdi_periods = []
            _cur_ds = simulation
            _seen_ds = set()
            while _cur_ds is not None and id(_cur_ds) not in _seen_ds:
                _seen_ds.add(id(_cur_ds))
                _dm_e = getattr(_cur_ds, "_ltss_ssdi_deleted_periods", None)
                if isinstance(_dm_e, set):
                    _b_ds = getattr(_cur_ds, "branch_name", "default")
                    for _dbn, _dp in _dm_e:
                        if _dbn == _b_ds:
                            _del_ssdi_periods.append(_dp)
                if getattr(_cur_ds, "_ltss_ssdi_fork_initialized", False):
                    break
                _cur_ds = getattr(_cur_ds, "parent_branch", None) or getattr(
                    _cur_ds, "parent", None
                )

            def _is_del_ctor_p(_p_str):
                try:
                    _p_chk = _ss_del_periods.period(_p_str)
                except Exception:
                    return False
                return any(
                    _dp == _p_chk
                    or (_dp.start <= _p_chk.start and _dp.stop >= _p_chk.stop)
                    for _dp in _del_ssdi_periods
                )

            for _en_m, _w_map in _sit_ctor_winning_ssdi.items():
                if _en_m not in sources.get("people", {}):
                    continue
                for _phys_k, (_p_str, _ev_m, _, _) in _w_map.items():
                    if _is_del_ctor_p(_p_str):
                        continue
                    try:
                        _p_obj_c = _ss_del_periods.period(_p_str)
                        _p_phys_c = _ss_del_periods.period(_phys_k)
                    except Exception:
                        _p_obj_c = None
                        _p_phys_c = None
                    if (
                        _p_obj_c is not None and _p_obj_c in _runtime_ssdi_set_periods
                    ) or (
                        _p_phys_c is not None and _p_phys_c in _runtime_ssdi_set_periods
                    ):
                        continue
                    sources["people"][_en_m].setdefault(
                        "social_security_disability", {}
                    )[_p_str] = _ev_m
    # Include runtime monthly SSDI overrides stored by LTSS hooks so
    # export_source_inputs / reload_source_inputs preserves them identically.
    ssdi_exact = getattr(simulation, "_ltss_ssdi_exact_inputs", None)
    if (
        isinstance(ssdi_exact, dict)
        and "social_security_disability" in simulation.tax_benefit_system.variables
    ):
        sim_bn = getattr(simulation, "branch_name", "default")
        ssdi_var = simulation.tax_benefit_system.variables["social_security_disability"]
        if not getattr(ssdi_var, "is_neutralized", False):
            from policyengine_us.tools.ltss_mn_inputs import _is_reformed_in_tbs

            for (rec_bn, rec_p), rec_arr in ssdi_exact.items():
                if rec_bn != sim_bn:
                    continue
                if _is_reformed_in_tbs(
                    simulation.tax_benefit_system,
                    "social_security_disability",
                    rec_p,
                ):
                    continue
                if str(rec_p.unit) == "month" and rec_p.size == 1:
                    if ssdi_var.is_input_variable():
                        for index, entity_name in enumerate(names["person"]):
                            source = sources["people"][entity_name]
                            source.setdefault("social_security_disability", {})[
                                str(rec_p)
                            ] = float(rec_arr[index])
                    else:
                        overrides.setdefault("social_security_disability", {})[
                            str(rec_p)
                        ] = rec_arr
    _prov_meta = _automatic_reported_metadata(simulation)
    if isinstance(_prov_meta, dict) and _synth_ssdi_slots:
        _synth_strs = {
            str(p_s) for p_s in _synth_ssdi_slots if p_s not in _gen_roll_slots
        }
        if _synth_strs:
            _prov_meta = dict(_prov_meta)
            if isinstance(_prov_meta.get("public_sources"), list):
                _prov_meta["public_sources"] = [
                    ent
                    for ent in _prov_meta["public_sources"]
                    if not (
                        isinstance(ent, dict)
                        and ent.get("name") == "social_security_disability"
                        and str(ent.get("period")) in _synth_strs
                    )
                ]
            if isinstance(_prov_meta.get("projected_reported"), dict):
                _pr_clean = {}
                for _rk, _rv in _prov_meta["projected_reported"].items():
                    if _rk == "social_security_disability_reported" and isinstance(
                        _rv, list
                    ):
                        _rv_f = [
                            x
                            for x in _rv
                            if str(x) not in _synth_strs
                            or str(x) in {str(p_i) for p_i in _indep_rep_slots}
                        ]
                        if _rv_f:
                            _pr_clean[_rk] = _rv_f
                    else:
                        _pr_clean[_rk] = _rv
                _prov_meta["projected_reported"] = _pr_clean
    return json.loads(
        json.dumps(
            {
                "version": 1,
                "sources": sources,
                "overrides": overrides,
                _PROVENANCE: _prov_meta,
                "default_input_period": str(simulation.default_input_period),
                "default_calculation_period": str(
                    simulation.default_calculation_period
                ),
            },
            cls=NpEncoder,
        )
    )


def reload_source_inputs(payload, **simulation_kwargs):
    """Reload complete snapshots, including legacy automatic projections."""
    from policyengine_us import Simulation

    if payload.get("version") != 1:
        raise ValueError("Unsupported source-input snapshot version")
    for period_name in ("default_input_period", "default_calculation_period"):
        simulation_kwargs.setdefault(period_name, payload[period_name])
    metadata = payload.get(_PROVENANCE)
    sources = payload["sources"]
    if metadata is not None:
        sources = {**sources, _PROVENANCE: metadata}
    simulation = Simulation(situation=sources, **simulation_kwargs)
    for name, periods in payload["overrides"].items():
        for period, values in periods.items():
            simulation.set_input(name, period, values)
    _refresh_input_variables(simulation)
    return simulation
