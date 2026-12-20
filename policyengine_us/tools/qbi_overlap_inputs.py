"""Track per-person explicit supply of passive partnership SE overlap."""

from functools import wraps
import threading

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.simulations.simulation_builder import SimulationBuilder

OVERLAP_VARIABLE = "eitc_passive_income_also_in_earned_income"
OVERLAP_EXPLICIT_MARKER = "eitc_passive_income_also_in_earned_income_is_explicit"

_builder_state = threading.local()


def _mark_person_period(person_data, period_key, default_period):
    if not isinstance(person_data, dict):
        return
    existing = person_data.get(OVERLAP_EXPLICIT_MARKER)
    if period_key is None:
        if existing is None:
            person_data[OVERLAP_EXPLICIT_MARKER] = True
        elif isinstance(existing, dict) and default_period is not None:
            existing.setdefault(default_period, True)
        return
    if existing is None:
        person_data[OVERLAP_EXPLICIT_MARKER] = {period_key: True}
    elif isinstance(existing, dict):
        existing[period_key] = True
    elif default_period is not None:
        person_data[OVERLAP_EXPLICIT_MARKER] = {
            default_period: existing,
            period_key: True,
        }
    else:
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
                if (
                    isinstance(idx, int)
                    and not isinstance(idx, bool)
                    and 0 <= idx < len(people_list)
                ):
                    axis_period = axis.get("period", default_period)
                    _mark_person_period(people_list[idx], axis_period, default_period)

    return situation


def install_qbi_overlap_input_tracking():
    """Keep the explicit-supply marker synchronized on direct set_input and delete."""
    set_input = Holder.set_input
    if getattr(set_input, "_tracks_qbi_overlap_inputs", False):
        return
    delete_arrays = Holder.delete_arrays
    build_from_entities = SimulationBuilder.build_from_entities
    build_from_dict = SimulationBuilder.build_from_dict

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
        has_marker = isinstance(input_dict, dict) and (
            OVERLAP_EXPLICIT_MARKER in input_dict
        )
        if not has_marker:
            return build_from_dict(
                self, tax_benefit_system, input_dict, simulation, *args, **kwargs
            )
        depth = getattr(_builder_state, "depth", 0)
        _builder_state.depth = depth + 1
        try:
            return build_from_dict(
                self, tax_benefit_system, input_dict, simulation, *args, **kwargs
            )
        finally:
            _builder_state.depth = depth

    @wraps(set_input)
    def set_overlap_input(holder, period, array, branch_name="default"):
        result = set_input(holder, period, array, branch_name)
        if (
            holder.variable.name == OVERLAP_VARIABLE
            and not holder.variable.is_neutralized
            and getattr(_builder_state, "depth", 0) == 0
        ):
            simulation = getattr(holder, "simulation", None)
            if (
                simulation is not None
                and OVERLAP_EXPLICIT_MARKER in simulation.tax_benefit_system.variables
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
    set_overlap_input._tracks_qbi_overlap_inputs = True
    SimulationBuilder.build_from_entities = tracked_build_from_entities
    SimulationBuilder.build_from_dict = tracked_build_from_dict
    Holder.set_input = set_overlap_input
    Holder.delete_arrays = delete_overlap_input
