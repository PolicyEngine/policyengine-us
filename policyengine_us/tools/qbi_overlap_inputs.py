"""Track per-person explicit supply of passive partnership SE overlap."""

from functools import wraps
import threading

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.periods import DAY, MONTH, YEAR, period as as_period
from policyengine_core.simulations.simulation import Simulation
from policyengine_core.simulations.simulation_builder import SimulationBuilder

OVERLAP_VARIABLE = "eitc_passive_income_also_in_earned_income"
OVERLAP_EXPLICIT_MARKER = "eitc_passive_income_also_in_earned_income_is_explicit"
QBI_PROVENANCE_SENSITIVE_VARS = (
    "partnership_income",
    "s_corp_income",
    "partnership_s_corp_income",
    "estate_income",
    "qualified_business_income",
    "sstb_qualified_business_income",
)

_builder_state = threading.local()


def _target_annual_periods(raw_period):
    """Annual Period list a Core YEAR-variable selector writes into, or None."""
    if raw_period is None or isinstance(raw_period, (bool, np.bool_)):
        return None
    try:
        p = as_period(raw_period)
    except Exception:
        return None
    if p is None or p.unit not in (DAY, MONTH, YEAR):
        return None
    if p.size < 1 or p.start.day != 1:
        return None
    if p.unit == YEAR:
        return [p] if p.size == 1 else None
    start = p.start
    end = start.offset(p.size, p.unit)
    is_date = p.unit == DAY and p.size == 1
    is_short_months = p.unit == MONTH and end < start.offset(1, YEAR)
    is_whole_years = end.day == 1 and end.month == start.month and end > start
    if is_date or is_short_months:
        return [start.period(YEAR)]
    if is_whole_years:
        years = []
        cur = start.period(YEAR)
        while cur.start < end:
            years.append(cur)
            cur = cur.offset(1)
        return years
    return None


def _canonical_year_keys(raw_period):
    """Return canonical annual period strings targeted by ``raw_period``."""
    years = _target_annual_periods(raw_period)
    if years:
        return [str(yr) for yr in years]
    if raw_period is None:
        return []
    try:
        p = as_period(raw_period)
        if p is not None:
            return [str(p)]
    except Exception:
        pass
    return [str(raw_period)]


def _canonical_period_key(raw_period):
    keys = _canonical_year_keys(raw_period)
    return (
        keys[0]
        if len(keys) == 1
        else (str(raw_period) if raw_period is not None else None)
    )


def _find_matching_key(mapping, year_key):
    for k in mapping:
        if year_key in _canonical_year_keys(k):
            return k
    return None


def _canonicalize_marker_dict(person_data):
    """Canonicalize equivalent annual/short-period keys in a person's marker dict."""
    if not isinstance(person_data, dict):
        return
    existing = person_data.get(OVERLAP_EXPLICIT_MARKER)
    if not isinstance(existing, dict):
        return
    canonical = {}
    for raw_key, raw_val in existing.items():
        if raw_val is None:
            continue
        target_keys = _canonical_year_keys(raw_key)
        if target_keys:
            for yr_key in target_keys:
                canonical[yr_key] = raw_val
        else:
            canonical[raw_key] = raw_val
    person_data[OVERLAP_EXPLICIT_MARKER] = canonical


def _mark_person_period(person_data, period_key, default_period, *, overwrite=False):
    if not isinstance(person_data, dict):
        return
    _canonicalize_marker_dict(person_data)
    existing = person_data.get(OVERLAP_EXPLICIT_MARKER)
    if period_key is None:
        if existing is None or overwrite:
            person_data[OVERLAP_EXPLICIT_MARKER] = True
        elif isinstance(existing, dict) and default_period is not None:
            for yr_key in _canonical_year_keys(default_period):
                if yr_key not in existing:
                    existing[yr_key] = True
        return
    target_keys = _canonical_year_keys(period_key) or [period_key]
    for yr_key in target_keys:
        existing = person_data.get(OVERLAP_EXPLICIT_MARKER)
        if existing is None:
            person_data[OVERLAP_EXPLICIT_MARKER] = {yr_key: True}
        elif isinstance(existing, dict):
            matched = _find_matching_key(existing, yr_key)
            if matched is not None:
                val = existing.pop(matched)
                existing[yr_key] = True if overwrite else val
            else:
                existing[yr_key] = True
        elif default_period is not None:
            def_keys = _canonical_year_keys(default_period)
            if yr_key in def_keys:
                if overwrite:
                    person_data[OVERLAP_EXPLICIT_MARKER] = {yr_key: True}
                else:
                    person_data[OVERLAP_EXPLICIT_MARKER] = {
                        dk: existing for dk in def_keys
                    }
            else:
                new_map = {dk: existing for dk in def_keys}
                new_map[yr_key] = True
                person_data[OVERLAP_EXPLICIT_MARKER] = new_map
        elif overwrite:
            person_data[OVERLAP_EXPLICIT_MARKER] = True


def mark_explicit_qbi_overlap_inputs(
    situation, default_period=None, tax_benefit_system=None
):
    """Record per-person explicit overlap inputs before SimulationBuilder expands arrays."""
    if not isinstance(situation, dict):
        return situation
    if tax_benefit_system is not None:
        overlap_var = tax_benefit_system.get_variable(OVERLAP_VARIABLE)
        if overlap_var is None or getattr(overlap_var, "is_neutralized", False):
            return situation
    people = situation.get("people")
    if not isinstance(people, dict) or not people:
        return situation

    for person_data in people.values():
        if not isinstance(person_data, dict):
            continue
        _canonicalize_marker_dict(person_data)
        if OVERLAP_VARIABLE not in person_data:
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
    extract_person_orig = Simulation.extract_person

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
        for holder, period, branch_name, preexisting in frame["pending_overlaps"]:
            sim = getattr(holder, "simulation", None)
            if (
                sim is None
                or OVERLAP_EXPLICIT_MARKER not in sim.tax_benefit_system.variables
            ):
                continue
            marker = holder.population.get_holder(OVERLAP_EXPLICIT_MARKER)
            if marker.variable.is_neutralized:
                continue
            target_years = _target_annual_periods(period) or [period]
            for yr in target_years:
                if yr in preexisting:
                    continue
                key = (id(sim), _canonical_period_key(yr), branch_name)
                if key in frame["marker_writes"]:
                    continue
                set_input(
                    marker,
                    yr,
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
        var_name = holder.variable.name
        preexisting = set()
        if (
            var_name == OVERLAP_VARIABLE
            and getattr(_builder_state, "depth", 0) == 0
            and not holder.variable.is_neutralized
        ):
            from policyengine_core.holders.helpers import (
                get_input_branch,
                get_stored_input,
            )

            try:
                p_obj = as_period(period)
            except Exception:
                p_obj = None
            target_years = _target_annual_periods(period) or []
            if p_obj is not None and p_obj.unit != YEAR and target_years:
                eff_branch = (
                    get_input_branch(holder)
                    if branch_name == "default"
                    else branch_name
                )
                for yr in target_years:
                    try:
                        if get_stored_input(holder, yr, eff_branch) is not None:
                            preexisting.add(yr)
                    except Exception:
                        pass
        result = set_input(holder, period, array, branch_name)
        if getattr(_builder_state, "depth", 0) == 0:
            stack = getattr(_builder_state, "flat_frames", None)
            if stack:
                frame = stack[-1]
                sim = getattr(holder, "simulation", None)
                if var_name == OVERLAP_EXPLICIT_MARKER and sim is not None:
                    for yr_k in _canonical_year_keys(period):
                        frame["marker_writes"].add((id(sim), yr_k, branch_name))
                elif (
                    var_name == OVERLAP_VARIABLE and not holder.variable.is_neutralized
                ):
                    frame["pending_overlaps"].append(
                        (holder, period, branch_name, preexisting)
                    )
            elif var_name == OVERLAP_VARIABLE and not holder.variable.is_neutralized:
                simulation = getattr(holder, "simulation", None)
                if (
                    simulation is not None
                    and OVERLAP_EXPLICIT_MARKER
                    in simulation.tax_benefit_system.variables
                ):
                    marker = holder.population.get_holder(OVERLAP_EXPLICIT_MARKER)
                    if not marker.variable.is_neutralized:
                        target_years = _target_annual_periods(period) or [period]
                        for yr in target_years:
                            if yr in preexisting:
                                continue
                            set_input(
                                marker,
                                yr,
                                np.ones(holder.population.count, dtype=bool),
                                branch_name,
                            )
        return result

    @wraps(delete_arrays)
    def delete_overlap_input(holder, period=None, branch_name="default"):
        marker = (
            holder.population._holders.get(OVERLAP_EXPLICIT_MARKER)
            if holder.variable.name == OVERLAP_VARIABLE
            else None
        )
        marker_periods_to_drop = []
        if marker is not None and period is None:
            try:
                marker_periods_to_drop = [
                    p
                    for bn, p in marker.get_known_branch_periods()
                    if bn == branch_name and p is not None
                ]
            except Exception:
                marker_periods_to_drop = []
        result = delete_arrays(holder, period, branch_name)
        if marker is not None:
            delete_arrays(marker, period, branch_name)
            sim = getattr(holder, "simulation", None)
            if sim is not None:
                if hasattr(sim, "_drop_values_that_may_depend_on"):
                    if period is None:
                        for yr in marker_periods_to_drop:
                            sim._drop_values_that_may_depend_on(
                                OVERLAP_EXPLICIT_MARKER, yr
                            )
                    else:
                        for yr in _target_annual_periods(period) or [period]:
                            sim._drop_values_that_may_depend_on(
                                OVERLAP_EXPLICIT_MARKER, yr
                            )
                fast_cache = getattr(sim, "_fast_cache", None)
                if isinstance(fast_cache, dict):
                    fast_cache.clear()
        return result

    @wraps(extract_person_orig)
    def tracked_extract_person(self, index=0, exclude_entities=("state",)):
        situation = extract_person_orig(
            self, index=index, exclude_entities=exclude_entities
        )
        try:
            person_pop = self.populations.get("person")
            if person_pop is None or not isinstance(situation, dict):
                return situation
            person_entity = person_pop.entity
            people_dict = situation.get(person_entity.plural)
            if not isinstance(people_dict, dict):
                return situation
            from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income_deduction import (
                _person_explicit_input_mask,
            )

            prefix = f"{person_entity.key}_"
            for person_name, person_data in people_dict.items():
                if not (
                    isinstance(person_name, str)
                    and person_name.startswith(prefix)
                    and isinstance(person_data, dict)
                ):
                    continue
                try:
                    p_idx = int(person_name[len(prefix) :]) - 1
                except ValueError:
                    continue
                if not (0 <= p_idx < person_pop.count):
                    continue
                for var_name in QBI_PROVENANCE_SENSITIVE_VARS:
                    raw = person_data.get(var_name)
                    if not isinstance(raw, dict):
                        continue
                    for p_str in list(raw.keys()):
                        val = raw[p_str]
                        if val != 0:
                            continue
                        mask = _person_explicit_input_mask(person_pop, var_name, p_str)
                        if not bool(mask[p_idx]):
                            raw.pop(p_str, None)
                    if not raw:
                        person_data.pop(var_name, None)
        except Exception:
            pass
        return situation

    tracked_build_from_entities._tracks_qbi_overlap_inputs = True
    tracked_build_from_dict._tracks_qbi_overlap_inputs = True
    tracked_build_from_variables._tracks_qbi_overlap_inputs = True
    tracked_build_from_dataset._tracks_qbi_overlap_inputs = True
    tracked_extract_person._tracks_qbi_overlap_inputs = True
    set_overlap_input._tracks_qbi_overlap_inputs = True
    SimulationBuilder.build_from_entities = tracked_build_from_entities
    SimulationBuilder.build_from_dict = tracked_build_from_dict
    SimulationBuilder.build_from_variables = tracked_build_from_variables
    Simulation.build_from_dataset = tracked_build_from_dataset
    Simulation.extract_person = tracked_extract_person
    Holder.set_input = set_overlap_input
    Holder.delete_arrays = delete_overlap_input
