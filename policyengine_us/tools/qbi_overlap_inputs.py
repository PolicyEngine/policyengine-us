"""Track per-person explicit supply of passive partnership SE overlap."""

from functools import wraps
import threading

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.periods import period as as_period
from policyengine_core.simulations.simulation import Simulation
from policyengine_core.simulations.simulation_builder import SimulationBuilder

OVERLAP_VARIABLE = "eitc_passive_income_also_in_earned_income"
OVERLAP_EXPLICIT_MARKER = "eitc_passive_income_also_in_earned_income_is_explicit"

_builder_state = threading.local()


def _canonical_period_key(raw_period):
    if raw_period is None:
        return None
    try:
        p = as_period(raw_period)
        if p is not None:
            return str(p)
    except Exception:
        pass
    return str(raw_period)


def _find_matching_key(mapping, period_key):
    target = _canonical_period_key(period_key)
    for k in mapping:
        if _canonical_period_key(k) == target:
            return k
    return None


def _mark_person_period(person_data, period_key, default_period, *, overwrite=False):
    if not isinstance(person_data, dict):
        return
    existing = person_data.get(OVERLAP_EXPLICIT_MARKER)
    if period_key is None:
        if existing is None or overwrite:
            person_data[OVERLAP_EXPLICIT_MARKER] = True
        elif isinstance(existing, dict) and default_period is not None:
            if _find_matching_key(existing, default_period) is None:
                existing[default_period] = True
        return
    if existing is None:
        person_data[OVERLAP_EXPLICIT_MARKER] = {period_key: True}
    elif isinstance(existing, dict):
        matched = _find_matching_key(existing, period_key)
        if matched is not None:
            if overwrite:
                existing[matched] = True
        else:
            existing[period_key] = True
    elif default_period is not None:
        if _canonical_period_key(period_key) == _canonical_period_key(default_period):
            if overwrite:
                person_data[OVERLAP_EXPLICIT_MARKER] = {period_key: True}
            else:
                person_data[OVERLAP_EXPLICIT_MARKER] = {default_period: existing}
        else:
            person_data[OVERLAP_EXPLICIT_MARKER] = {
                default_period: existing,
                period_key: True,
            }
    elif overwrite:
        person_data[OVERLAP_EXPLICIT_MARKER] = True


def mark_explicit_qbi_overlap_inputs(situation, default_period=None):
    """Record per-person explicit overlap inputs before SimulationBuilder expands arrays."""
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict) or not people:
        return situation

    for person_data in people.values():
        if not isinstance(person_data, dict) or OVERLAP_VARIABLE not in person_data:
            continue
        raw = person_data[OVERLAP_VARIABLE]
        if raw is None:
            continue
        if isinstance(raw, dict):
            for key, value in raw.items():
                if value is not None:
                    _mark_person_period(person_data, key, default_period)
        else:
            _mark_person_period(person_data, default_period, default_period)

    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        people_list = list(people.values())
        for group in axes:
            if not isinstance(group, (list, tuple)):
                continue
            for axis in group:
                if not isinstance(axis, dict) or axis.get("name") != OVERLAP_VARIABLE:
                    continue
                idx = axis.get("index", 0)
                if isinstance(idx, (int, np.integer)) and not isinstance(
                    idx, (bool, np.bool_)
                ):
                    idx_int = int(idx)
                    if 0 <= idx_int < len(people_list):
                        axis_period = axis.get("period")
                        if axis_period is None:
                            axis_period = default_period
                        _mark_person_period(
                            people_list[idx_int],
                            axis_period,
                            default_period,
                            overwrite=True,
                        )

    return situation


def install_qbi_overlap_input_tracking():
    """Keep the explicit-supply marker synchronized on direct set_input and delete."""
    set_input = Holder.set_input
    if getattr(set_input, "_tracks_qbi_overlap_inputs", False):
        return
    delete_arrays = Holder.delete_arrays
    build_from_entities = SimulationBuilder.build_from_entities
    build_from_dict = SimulationBuilder.build_from_dict
    build_from_variables = SimulationBuilder.build_from_variables
    build_from_dataset = Simulation.build_from_dataset

    def _run_flat_build(fn, *args, **kwargs):
        stack = getattr(_builder_state, "flat_frames", None)
        if stack is None:
            stack = []
            _builder_state.flat_frames = stack
        frame = {"marker_writes": set(), "pending_overlaps": []}
        stack.append(frame)
        try:
            result = fn(*args, **kwargs)
        finally:
            stack.pop()
        for holder, period, branch_name in frame["pending_overlaps"]:
            sim = getattr(holder, "simulation", None)
            if (
                sim is None
                or OVERLAP_EXPLICIT_MARKER not in sim.tax_benefit_system.variables
            ):
                continue
            key = (id(sim), _canonical_period_key(period), branch_name)
            if key in frame["marker_writes"]:
                continue
            marker = holder.population.get_holder(OVERLAP_EXPLICIT_MARKER)
            if not marker.variable.is_neutralized:
                set_input(
                    marker,
                    period,
                    np.ones(holder.population.count, dtype=bool),
                    branch_name,
                )
        return result

    @wraps(build_from_entities)
    def tracked_build_from_entities(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        depth = getattr(_builder_state, "depth", 0)
        _builder_state.depth = depth + 1
        try:
            return build_from_entities(self, tax_benefit_system, input_dict, simulation)
        finally:
            _builder_state.depth = depth

    @wraps(build_from_dict)
    def tracked_build_from_dict(
        self, tax_benefit_system, input_dict, simulation=None, *args, **kwargs
    ):
        return _run_flat_build(
            build_from_dict,
            self,
            tax_benefit_system,
            input_dict,
            simulation,
            *args,
            **kwargs,
        )

    @wraps(build_from_variables)
    def tracked_build_from_variables(
        self, tax_benefit_system, input_dict, simulation=None, *args, **kwargs
    ):
        return _run_flat_build(
            build_from_variables,
            self,
            tax_benefit_system,
            input_dict,
            simulation,
            *args,
            **kwargs,
        )

    @wraps(build_from_dataset)
    def tracked_build_from_dataset(self, *args, **kwargs):
        return _run_flat_build(build_from_dataset, self, *args, **kwargs)

    @wraps(set_input)
    def set_overlap_input(holder, period, array, branch_name="default"):
        result = set_input(holder, period, array, branch_name)
        var_name = holder.variable.name
        if getattr(_builder_state, "depth", 0) == 0:
            stack = getattr(_builder_state, "flat_frames", None)
            if stack:
                frame = stack[-1]
                sim = getattr(holder, "simulation", None)
                if var_name == OVERLAP_EXPLICIT_MARKER and sim is not None:
                    frame["marker_writes"].add(
                        (id(sim), _canonical_period_key(period), branch_name)
                    )
                elif (
                    var_name == OVERLAP_VARIABLE and not holder.variable.is_neutralized
                ):
                    frame["pending_overlaps"].append((holder, period, branch_name))
            elif var_name == OVERLAP_VARIABLE and not holder.variable.is_neutralized:
                simulation = getattr(holder, "simulation", None)
                if (
                    simulation is not None
                    and OVERLAP_EXPLICIT_MARKER
                    in simulation.tax_benefit_system.variables
                ):
                    marker = holder.population.get_holder(OVERLAP_EXPLICIT_MARKER)
                    if not marker.variable.is_neutralized:
                        set_input(
                            marker,
                            period,
                            np.ones(holder.population.count, dtype=bool),
                            branch_name,
                        )
        return result

    @wraps(delete_arrays)
    def delete_overlap_input(holder, period=None, branch_name="default"):
        result = delete_arrays(holder, period, branch_name)
        if holder.variable.name == OVERLAP_VARIABLE:
            marker = holder.population._holders.get(OVERLAP_EXPLICIT_MARKER)
            if marker is not None:
                delete_arrays(marker, period, branch_name)
        return result

    tracked_build_from_entities._tracks_qbi_overlap_inputs = True
    tracked_build_from_dict._tracks_qbi_overlap_inputs = True
    tracked_build_from_variables._tracks_qbi_overlap_inputs = True
    tracked_build_from_dataset._tracks_qbi_overlap_inputs = True
    set_overlap_input._tracks_qbi_overlap_inputs = True
    SimulationBuilder.build_from_entities = tracked_build_from_entities
    SimulationBuilder.build_from_dict = tracked_build_from_dict
    SimulationBuilder.build_from_variables = tracked_build_from_variables
    Simulation.build_from_dataset = tracked_build_from_dataset
    Holder.set_input = set_overlap_input
    Holder.delete_arrays = delete_overlap_input
