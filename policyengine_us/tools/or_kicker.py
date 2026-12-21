from collections import defaultdict
from contextvars import ContextVar
import copy
import math
import os
import uuid

import numpy as np
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import (
    DAY,
    ETERNITY,
    MONTH,
    YEAR,
    key_period_size,
    period as as_period,
)
from policyengine_core.simulations.helpers import transform_to_strict_syntax
from policyengine_core.tools import eval_expression

from policyengine_us.tools.general import has_input_for_period


OR_TAX_BEFORE_CREDITS = "or_income_tax_before_credits"
REPORTED_OR_TAX_BEFORE_CREDITS = "or_reported_income_tax_before_credits"
OR_PRIOR_YEAR_TAX = "or_tax_before_credits_in_prior_year"
REPORTED_OR_PRIOR_YEAR_TAX = "or_reported_tax_before_credits_in_prior_year"
OR_OTHER_STATE_CREDIT = "or_credit_for_taxes_paid_to_another_state"
REPORTED_OR_OTHER_STATE_CREDIT = "or_reported_credit_for_taxes_paid_to_another_state"
OR_MISSING_REPORTED_SENTINEL = -1e30
OR_MISSING_REPORTED_THRESHOLD = -1e20
OR_REPORTED_INPUT_COMPANIONS = {
    OR_TAX_BEFORE_CREDITS: REPORTED_OR_TAX_BEFORE_CREDITS,
    OR_PRIOR_YEAR_TAX: REPORTED_OR_PRIOR_YEAR_TAX,
    OR_OTHER_STATE_CREDIT: REPORTED_OR_OTHER_STATE_CREDIT,
}
OR_REPORTED_TO_PUBLIC = {rep: pub for pub, rep in OR_REPORTED_INPUT_COMPANIONS.items()}
OR_KICKER_CANONICAL_VARIABLES = (
    (OR_TAX_BEFORE_CREDITS, REPORTED_OR_TAX_BEFORE_CREDITS),
    (OR_PRIOR_YEAR_TAX, REPORTED_OR_PRIOR_YEAR_TAX),
    (OR_OTHER_STATE_CREDIT, REPORTED_OR_OTHER_STATE_CREDIT),
)
OR_BUILD_WRITTEN_YEARS = ContextVar("OR_BUILD_WRITTEN_YEARS", default=None)
OR_BUILD_DEFER_CLEAR = ContextVar("OR_BUILD_DEFER_CLEAR", default=None)
OR_BUILD_UNIT_META = ContextVar("OR_BUILD_UNIT_META", default=None)
OR_BUILD_F32_MASK = ContextVar("OR_BUILD_F32_MASK", default=None)
OR_SNAPSHOT_ACTIVE = ContextVar("OR_SNAPSHOT_ACTIVE", default=None)
OR_DISK_BACKUP = ContextVar("OR_DISK_BACKUP", default=None)


def oregon_kicker_target_years(key):
    """Annual Period list a Core YEAR-variable selector writes into, or None."""
    if isinstance(key, (bool, np.bool_)):
        return None
    try:
        period = as_period(key)
    except (ValueError, TypeError):
        return None
    if period is None or period.unit not in (DAY, MONTH, YEAR):
        return None
    if period.size < 1 or period.start.day != 1:
        return None
    if period.unit == YEAR:
        # Core stores multi-year YEAR periods (e.g. year:2023:2) verbatim as
        # aggregate periods without dividing them into annual sub-periods.
        return [period] if period.size == 1 else None
    start = period.start
    end = start.offset(period.size, period.unit)
    is_date = period.unit == DAY and period.size == 1
    is_short_months = period.unit == MONTH and end < start.offset(1, YEAR)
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


def annual_oregon_kicker_period(key):
    """Annual period a single-year Core YEAR-variable selector stores into, or None."""
    years = oregon_kicker_target_years(key)
    if years is not None and len(years) == 1:
        return years[0]
    return None


_annual_period = annual_oregon_kicker_period


def _is_float32_input(amount):
    return isinstance(amount, np.float32)


def _eval_numeric_input(value):
    """Evaluate scalar string arithmetic expressions matching Core's parser."""
    return eval_expression(value) if isinstance(value, str) else value


def _is_valid_numeric_input(value):
    """Return True if ``value`` parses as a non-NaN numeric scalar for Core float inputs."""
    try:
        val = float(_eval_numeric_input(value))
        return not math.isnan(val)
    except Exception:
        return False


def _unit_slot_map(tax_units, meta):
    """Map each tax_unit ID to its canonical unit slot index and total count."""
    retained_ids = meta.get("retained_ids") if isinstance(meta, dict) else None
    cand_map = (
        {str(eid): idx for idx, eid in enumerate(retained_ids)}
        if isinstance(retained_ids, (list, tuple)) and retained_ids
        else {}
    )
    has_tus = isinstance(tax_units, dict) and bool(tax_units)
    use_retained = bool(cand_map) and any(str(uid) in cand_map for uid in tax_units)
    if use_retained:
        used_slots = {cand_map[str(uid)] for uid in tax_units if str(uid) in cand_map}
        n_u = max(len(retained_ids), len(tax_units))
        free_slots = iter(i for i in range(n_u) if i not in used_slots)
    else:
        n_u = len(tax_units) if has_tus else 1
        free_slots = iter(())
    slot_map = {}
    for raw_idx, uid in enumerate(tax_units):
        if use_retained:
            slot_map[uid] = (
                cand_map[str(uid)]
                if str(uid) in cand_map
                else next(free_slots, raw_idx)
            )
        else:
            slot_map[uid] = raw_idx
    return n_u, slot_map


def _lookup_unit_pub(unit_pub, var_name, bk, row_idx):
    if not isinstance(unit_pub, dict) or var_name is None:
        return False
    info = unit_pub.get((var_name, bk))
    if info is None:
        return False
    rec_n, pub_idxs = info
    if rec_n <= 0:
        return False
    return (row_idx % rec_n) in pub_idxs


def _is_unit_declared(declared_units, var_name, row_idx):
    if not isinstance(declared_units, dict) or var_name is None:
        return False
    info = declared_units.get(var_name)
    if info is None:
        return False
    if isinstance(info, tuple) and len(info) == 2:
        rec_n, decl_idxs = info
        if rec_n > 0:
            return (row_idx % rec_n) in decl_idxs
        return row_idx in decl_idxs
    return row_idx in info


def _matches_core_float_total(total, known_values, *, is_float32=False):
    """Match Core's set_input_divide_by_period float32 midpoint and replay rules."""
    if not math.isfinite(total):
        return False
    known = 0.0
    lower = 0.0
    upper = 0.0
    for val in known_values:
        v = float(np.float32(val))
        known += v
        below = float(np.nextafter(np.float32(v), np.float32(-np.inf)))
        above = float(np.nextafter(np.float32(v), np.float32(np.inf)))
        lower += (v + below) / 2.0
        upper += (v + above) / 2.0
    if lower <= total <= upper:
        return True
    if is_float32 and np.float32(total) == np.float32(known):
        return True
    return False


def _complete_tax_units(situation, tax_units):
    # Match Core's SimulationBuilder.place_people_in_no_group: if the only
    # declared tax unit lists nobody, Core assigns everyone to it; otherwise
    # each unlisted person gets a singleton in declared person order.
    people = situation.get("people")
    if not isinstance(people, dict):
        return
    people_ids = list(map(str, people))
    assigned = set()
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict):
            return
        members = transform_to_strict_syntax(tax_unit.get("members", []))
        if not isinstance(members, list) or any(
            not isinstance(member, str) for member in members
        ):
            return
        assigned.update(members)

    unassigned = [person for person in people_ids if person not in assigned]
    if len(tax_units) == 1 and len(unassigned) == len(people_ids):
        return

    unit_ids = set(map(str, tax_units))
    for person in unassigned:
        unit_id = person
        while unit_id in unit_ids:
            unit_id = f"{unit_id}_"
        tax_units[unit_id] = {"members": [person]}
        unit_ids.add(unit_id)


def _lookup_unit_rank(unit_order, var_name, bk, row_idx, fallback):
    if not isinstance(unit_order, dict) or var_name is None:
        return fallback
    info = unit_order.get((var_name, bk))
    if info is None:
        return fallback
    rec_n, rank_map = info
    if rec_n <= 0:
        return fallback
    return rank_map.get(row_idx % rec_n, fallback)


def _lookup_unit_f32(unit_f32, var_name, bk, row_idx):
    if not isinstance(unit_f32, dict) or var_name is None:
        return False
    info = unit_f32.get((var_name, bk))
    if info is None:
        return False
    rec_n, f32_map = info
    if rec_n <= 0:
        return False
    return bool(f32_map.get(row_idx % rec_n, False))


def record_or_build_unit_meta(situation, default_period, meta, *, merge_only=False):
    """Record per-unit period declaration order and float32 provenance with per-key unit counts."""
    if meta is None or not isinstance(situation, dict):
        return
    tax_units = situation.get("tax_units")
    axes = situation.get("axes")
    has_tus = isinstance(tax_units, dict) and bool(tax_units)
    has_axes = isinstance(axes, (list, tuple)) and bool(axes)
    if not has_tus and not has_axes:
        return
    if not has_tus:
        tax_units = {}

    unit_order = meta.setdefault("unit_order", {})
    unit_f32 = meta.setdefault("unit_f32", {})
    unit_supplied = meta.setdefault("unit_supplied", {})
    declared_units = meta.setdefault("declared_units", {})
    n_u, slot_map = _unit_slot_map(tax_units, meta)
    meta["n_units"] = n_u
    tracked_vars = set(OR_REPORTED_INPUT_COMPANIONS) | set(
        OR_REPORTED_INPUT_COMPANIONS.values()
    )

    def _mark_declared(tname, u_idx):
        prev = declared_units.get(tname)
        if isinstance(prev, tuple) and len(prev) == 2 and prev[0] == n_u:
            prev[1].add(u_idx)
        else:
            declared_units[tname] = (n_u, {u_idx})

    def _mark_supplied(tname, bk, u_idx):
        prev = unit_supplied.get((tname, bk))
        if prev is not None and prev[0] == n_u:
            prev[1].add(u_idx)
        else:
            unit_supplied[(tname, bk)] = (n_u, {u_idx})

    def _set_order(tname, bk, u_idx, rank):
        prev = unit_order.get((tname, bk))
        if prev is not None and prev[0] == n_u:
            if u_idx not in prev[1]:
                prev[1][u_idx] = rank
        else:
            unit_order[(tname, bk)] = (n_u, {u_idx: rank})

    def _set_f32(tname, bk, u_idx, flag):
        prev = unit_f32.get((tname, bk))
        if prev is not None and prev[0] == n_u:
            prev[1][u_idx] = flag
        else:
            unit_f32[(tname, bk)] = (n_u, {u_idx: flag})

    def _next_rank_for(tname, u_idx):
        max_rank = -1
        for (vn, _bk), (rec_n, rmap) in unit_order.items():
            if vn == tname and rec_n == n_u and u_idx in rmap:
                if rmap[u_idx] > max_rank:
                    max_rank = rmap[u_idx]
        return max_rank + 1

    for uid, tax_unit in tax_units.items():
        unit_idx = slot_map[uid]
        if isinstance(tax_unit, dict):
            cleared_order = set()
            for var_name in tax_unit:
                if var_name not in tracked_vars:
                    continue
                raw_reports = tax_unit[var_name]
                target_names = [var_name]
                comp = OR_REPORTED_INPUT_COMPANIONS.get(var_name)
                if comp is not None:
                    target_names.append(comp)
                if isinstance(raw_reports, dict):
                    items = list(raw_reports.items())
                elif raw_reports is not None and default_period is not None:
                    items = [(default_period, raw_reports)]
                else:
                    continue

                for tname in target_names:
                    _mark_declared(tname, unit_idx)
                    for k, v in items:
                        if v is None:
                            continue
                        try:
                            pk = as_period(k)
                        except (ValueError, TypeError):
                            continue
                        if pk is None:
                            continue
                        _mark_supplied(tname, str(pk), unit_idx)

                if not merge_only and (var_name, unit_idx) not in cleared_order:
                    cleared_order.add((var_name, unit_idx))
                    for (vn, _bk), (rec_n, rmap) in list(unit_order.items()):
                        if vn == var_name and rec_n == n_u:
                            rmap.pop(unit_idx, None)
                next_rank = _next_rank_for(var_name, unit_idx)
                for k, v in items:
                    if v is None:
                        continue
                    try:
                        pk = as_period(k)
                    except (ValueError, TypeError):
                        continue
                    if pk is None:
                        continue
                    bk = str(pk)
                    _set_order(var_name, bk, unit_idx, next_rank)
                    next_rank += 1
                    _set_f32(var_name, bk, unit_idx, _is_float32_input(v))

    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if not isinstance(group, (list, tuple)):
                continue
            for axis in group:
                if not isinstance(axis, dict):
                    continue
                ax_name = axis.get("name")
                if ax_name not in tracked_vars:
                    continue
                raw_p = axis.get("period")
                eff_p = default_period if raw_p is None else raw_p
                try:
                    pk = as_period(eff_p)
                except (ValueError, TypeError):
                    continue
                if pk is None:
                    continue
                bk = str(pk)
                idx = axis.get("index", 0)
                idx_key = int(idx) if isinstance(idx, (int, np.integer)) else 0
                target_names = [ax_name]
                comp = OR_REPORTED_INPUT_COMPANIONS.get(ax_name)
                if comp is not None:
                    target_names.append(comp)
                ax_min = axis.get("min")
                ax_max = axis.get("max")
                ax_cnt = axis.get("count", 1)
                try:
                    cnt_int = int(ax_cnt)
                except Exception:
                    cnt_int = 1
                if cnt_int == 1:
                    # Core's multidimensional count=1 path uses np.asarray(start)
                    # and ignores any unused max value.
                    try:
                        ax_is_f32 = (
                            np.asarray(ax_min).dtype == np.float32
                            if ax_min is not None
                            else False
                        )
                    except Exception:
                        ax_is_f32 = _is_float32_input(ax_min)
                else:
                    try:
                        ax_is_f32 = (
                            np.linspace(ax_min, ax_max, cnt_int).dtype == np.float32
                            if ax_min is not None and ax_max is not None
                            else False
                        )
                    except Exception:
                        ax_is_f32 = _is_float32_input(ax_min) and _is_float32_input(
                            ax_max
                        )
                for tname in target_names:
                    _mark_declared(tname, idx_key)
                    _mark_supplied(tname, bk, idx_key)
                _set_order(ax_name, bk, idx_key, _next_rank_for(ax_name, idx_key))
                _set_f32(ax_name, bk, idx_key, ax_is_f32)


def _move_sparse_variable(
    situation,
    tax_units,
    default_period,
    public_var,
    reported_var,
    tax_benefit_system=None,
    meta=None,
):
    if tax_benefit_system is not None:
        pub_v = tax_benefit_system.variables.get(public_var)
        if pub_v is not None and getattr(pub_v, "is_neutralized", False):
            return

    has_axis = any(
        isinstance(axis, dict)
        and axis.get("name") == public_var
        and oregon_kicker_target_years(
            default_period if axis.get("period") is None else axis.get("period")
        )
        is not None
        for group in situation.get("axes") or ()
        if isinstance(group, (list, tuple))
        for axis in group
    )
    has_target_unit_input = False
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        raw_reports = tax_unit[public_var]
        if isinstance(raw_reports, dict):
            if any(
                v is not None and oregon_kicker_target_years(k) is not None
                for k, v in raw_reports.items()
            ):
                has_target_unit_input = True
                break
        elif (
            raw_reports is not None
            and default_period is not None
            and oregon_kicker_target_years(default_period) is not None
        ):
            has_target_unit_input = True
            break

    if not has_axis and not has_target_unit_input:
        return

    # Check whether all tax units supply identical canonical single-year YEAR
    # keys with no axes (dense); otherwise move target-year raw inputs and axes
    # verbatim to the sentinel-backed companion variable so Core's own
    # SimulationBuilder executes every axis group, duplicate check, expression,
    # dtype, and key_period_size division identically to a single-unit build
    # while preserving OR_MISSING_REPORTED_SENTINEL for omitted units and
    # keeping multi-year YEAR selectors (e.g. year:2023:2) on the public var.
    is_fully_dense_annual = not has_axis
    common_year_keys = None
    if is_fully_dense_annual:
        for tax_unit in tax_units.values():
            if not isinstance(tax_unit, dict) or public_var not in tax_unit:
                is_fully_dense_annual = False
                break
            raw_reports = tax_unit[public_var]
            if isinstance(raw_reports, dict):
                unit_keys = set()
                for k, v in raw_reports.items():
                    if v is None:
                        continue
                    if oregon_kicker_target_years(k) is None:
                        continue
                    try:
                        pk = as_period(k)
                    except (ValueError, TypeError):
                        is_fully_dense_annual = False
                        break
                    if pk is None or pk.unit != YEAR or pk.size != 1:
                        is_fully_dense_annual = False
                        break
                    unit_keys.add(str(pk))
                if not is_fully_dense_annual or not unit_keys:
                    is_fully_dense_annual = False
                    break
                if common_year_keys is None:
                    common_year_keys = unit_keys
                elif unit_keys != common_year_keys:
                    is_fully_dense_annual = False
                    break
            elif raw_reports is not None and default_period is not None:
                if oregon_kicker_target_years(default_period) is None:
                    is_fully_dense_annual = False
                    break
                try:
                    pk = as_period(default_period)
                except (ValueError, TypeError):
                    is_fully_dense_annual = False
                    break
                if pk is None or pk.unit != YEAR or pk.size != 1:
                    is_fully_dense_annual = False
                    break
                unit_keys = {str(pk)}
                if common_year_keys is None:
                    common_year_keys = unit_keys
                elif unit_keys != common_year_keys:
                    is_fully_dense_annual = False
                    break
            else:
                is_fully_dense_annual = False
                break

    if is_fully_dense_annual:
        return False

    active_meta = meta if meta is not None else (OR_BUILD_UNIT_META.get() or {})
    unit_pub_orig = active_meta.setdefault("unit_public_origin", {})
    colliding_map = active_meta.setdefault("colliding_pub", {})
    colliding_axis_units = active_meta.setdefault("colliding_pub_axis_units", {})
    n_u, slot_map = _unit_slot_map(tax_units, active_meta)
    moved_any = False

    # Record per-unit canonical periods already supplied by the companion
    # variable (in tax_units or axes) BEFORE moving public inputs, so public
    # axes only collide on units that actually supply the companion and
    # reported axes still detect conflicts with public aggregates on that unit.
    orig_rep_unit_periods = set()
    orig_rep_axis_unit_periods = set()
    for _uid_r, _tu_r in tax_units.items():
        if not isinstance(_tu_r, dict) or reported_var not in _tu_r:
            continue
        _u_idx_r = slot_map[_uid_r]
        _rv_raw = _tu_r[reported_var]
        if isinstance(_rv_raw, dict):
            for _rk, _rv_v in _rv_raw.items():
                if _rv_v is None:
                    continue
                try:
                    _rp = as_period(_rk)
                    _rc = str(_rp) if _rp is not None else str(_rk)
                except (ValueError, TypeError):
                    _rc = str(_rk)
                orig_rep_unit_periods.add((_u_idx_r, _rc))
        elif _rv_raw is not None and default_period is not None:
            try:
                _rp = as_period(default_period)
                _rc = str(_rp) if _rp is not None else str(default_period)
            except (ValueError, TypeError):
                _rc = str(default_period)
            orig_rep_unit_periods.add((_u_idx_r, _rc))
    for _grp_r in situation.get("axes") or ():
        if not isinstance(_grp_r, (list, tuple)):
            continue
        for _ax_r in _grp_r:
            if isinstance(_ax_r, dict) and _ax_r.get("name") == reported_var:
                _ap_r = (
                    default_period
                    if _ax_r.get("period") is None
                    else _ax_r.get("period")
                )
                try:
                    _rp = as_period(_ap_r)
                    _rc = str(_rp) if _rp is not None else str(_ap_r)
                except (ValueError, TypeError):
                    _rc = str(_ap_r)
                _ax_i_r = _ax_r.get("index", 0)
                _ax_ik_r = int(_ax_i_r) if isinstance(_ax_i_r, (int, np.integer)) else 0
                orig_rep_unit_periods.add((_ax_ik_r, _rc))
                orig_rep_axis_unit_periods.add((_ax_ik_r, _rc))

    def _mark_pub_origin(canon, u_idx):
        prev = unit_pub_orig.get((reported_var, canon))
        if prev is not None and prev[0] == n_u:
            prev[1].add(u_idx)
        else:
            unit_pub_orig[(reported_var, canon)] = (n_u, {u_idx})

    def _merge_moved_into_existing_rep(existing_rep, moved_dict, u_idx, kept_dict):
        nonlocal moved_any
        existing_canon = {}
        for ek, ev in list(existing_rep.items()):
            try:
                ep = as_period(ek)
                canon = str(ep) if ep is not None else str(ek)
            except (ValueError, TypeError):
                canon = str(ek)
            if ev is not None:
                existing_canon[canon] = ek
        for k, v in moved_dict.items():
            try:
                pk = as_period(k)
                canon = str(pk) if pk is not None else str(k)
            except (ValueError, TypeError):
                pk = None
                canon = str(k)
            if canon in existing_canon or (u_idx, canon) in orig_rep_axis_unit_periods:
                if not _is_valid_numeric_input(v):
                    # Preserve invalid public value on public_var so Core raises
                    # SituationParsingError identically to the dense path.
                    kept_dict[k] = v
                    continue
                if pk is not None:
                    # Public/reported collision (YEAR or non-YEAR, scalar or axis):
                    # apply public first in Phase 1 so Phase 2 overwrites or detects
                    # conflicts identically to a single-unit Core build.
                    colliding_map.setdefault(reported_var, []).append(
                        (n_u, u_idx, pk, v, _is_float32_input(v))
                    )
                    moved_any = True
                continue
            # Remove any None-valued colliding key (including int/str equivalents)
            # so explicit public values are never shadowed by null companion entries.
            for ek in list(existing_rep):
                if existing_rep[ek] is not None:
                    continue
                try:
                    ep = as_period(ek)
                    ec = str(ep) if ep is not None else str(ek)
                except (ValueError, TypeError):
                    ec = str(ek)
                if ec == canon:
                    del existing_rep[ek]
            existing_rep[k] = v
            _mark_pub_origin(canon, u_idx)
            moved_any = True

    def _record_pub_origin(moved_dict, u_idx):
        nonlocal moved_any
        for k in moved_dict:
            try:
                pk = as_period(k)
                canon = str(pk) if pk is not None else str(k)
            except (ValueError, TypeError):
                canon = str(k)
            _mark_pub_origin(canon, u_idx)
            moved_any = True

    for uid, tax_unit in tax_units.items():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        u_idx = slot_map[uid]
        raw_reports = tax_unit[public_var]
        if isinstance(raw_reports, dict):
            moved = {}
            kept = {}
            for k, v in raw_reports.items():
                if v is not None and oregon_kicker_target_years(k) is not None:
                    moved[k] = v
                else:
                    kept[k] = v
            if not moved:
                continue
            existing_rep = tax_unit.get(reported_var)
            if (
                not isinstance(existing_rep, dict)
                and existing_rep is not None
                and default_period is None
            ):
                # Preserve invalid scalar companion without default_period so Core
                # raises SituationParsingError instead of silently discarding it.
                continue
            if isinstance(existing_rep, dict):
                _merge_moved_into_existing_rep(existing_rep, moved, u_idx, kept)
            elif existing_rep is None:
                fresh_rep = {}
                _merge_moved_into_existing_rep(fresh_rep, moved, u_idx, kept)
                if fresh_rep:
                    tax_unit[reported_var] = fresh_rep
            else:
                merged_rep = {default_period: existing_rep}
                _merge_moved_into_existing_rep(merged_rep, moved, u_idx, kept)
                tax_unit[reported_var] = merged_rep
            if kept:
                tax_unit[public_var] = kept
            else:
                del tax_unit[public_var]
        elif raw_reports is not None:
            if (
                default_period is not None
                and oregon_kicker_target_years(default_period) is not None
            ):
                kept_scalar = {}
                existing_rep = tax_unit.get(reported_var)
                if isinstance(existing_rep, dict):
                    _merge_moved_into_existing_rep(
                        existing_rep,
                        {default_period: raw_reports},
                        u_idx,
                        kept_scalar,
                    )
                elif existing_rep is None:
                    fresh_rep = {}
                    _merge_moved_into_existing_rep(
                        fresh_rep,
                        {default_period: raw_reports},
                        u_idx,
                        kept_scalar,
                    )
                    if fresh_rep:
                        tax_unit[reported_var] = fresh_rep
                else:
                    merged_rep = {default_period: existing_rep}
                    _merge_moved_into_existing_rep(
                        merged_rep,
                        {default_period: raw_reports},
                        u_idx,
                        kept_scalar,
                    )
                    tax_unit[reported_var] = merged_rep
                if kept_scalar:
                    tax_unit[public_var] = kept_scalar
                else:
                    del tax_unit[public_var]

    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        new_axes = []
        for group in axes:
            if not isinstance(group, (list, tuple)):
                new_axes.append(group)
                continue
            new_group = []
            for axis in group:
                ax_eff_p = (
                    (
                        default_period
                        if axis.get("period") is None
                        else axis.get("period")
                    )
                    if isinstance(axis, dict)
                    else None
                )
                if (
                    isinstance(axis, dict)
                    and axis.get("name") == public_var
                    and oregon_kicker_target_years(ax_eff_p) is not None
                ):
                    try:
                        _ax_p = as_period(ax_eff_p)
                        _ax_canon = str(_ax_p) if _ax_p is not None else str(ax_eff_p)
                    except (ValueError, TypeError):
                        _ax_canon = str(ax_eff_p)
                    idx = axis.get("index", 0)
                    idx_key = int(idx) if isinstance(idx, (int, np.integer)) else 0
                    if (idx_key, _ax_canon) in orig_rep_unit_periods:
                        # Companion already supplies this period for this unit:
                        # keep the axis on public_var so Core expands the grid
                        # without overwriting reported_var, and route only the
                        # axis rows into Phase 1.
                        prev_ca = colliding_axis_units.get((public_var, _ax_canon))
                        if prev_ca is not None and prev_ca[0] == n_u:
                            prev_ca[1].add(idx_key)
                        else:
                            colliding_axis_units[(public_var, _ax_canon)] = (
                                n_u,
                                {idx_key},
                            )
                        moved_any = True
                        new_group.append(axis)
                    else:
                        ax_copy = dict(axis)
                        ax_copy["name"] = reported_var
                        _record_pub_origin({ax_eff_p: True}, idx_key)
                        new_group.append(ax_copy)
                else:
                    new_group.append(axis)
            new_axes.append(new_group)
        situation["axes"] = new_axes
    return moved_any


def move_sparse_oregon_tax_inputs(situation, default_period, tax_benefit_system=None):
    """Keep the supplied entries of sparse annual Oregon kicker tax inputs."""
    tax_units = situation.get("tax_units")
    has_tus = isinstance(tax_units, dict)
    axes = situation.get("axes")
    if not has_tus and not isinstance(axes, (list, tuple)):
        return
    if not has_tus:
        tax_units = {}

    public_vars = {pub for pub, _ in OR_KICKER_CANONICAL_VARIABLES}
    tracked_vars = (
        public_vars
        | {rep for _, rep in OR_KICKER_CANONICAL_VARIABLES}
        | {OR_OTHER_STATE_CREDIT}
    )
    meta = OR_BUILD_UNIT_META.get()
    if meta is None:
        # Standalone preprocess_situation() returns plain JSON-safe dicts
        # without moving public inputs into hidden subclass attributes; only
        # expand bare scalars against default_period so passing the output to
        # SimulationBuilder(default_period=None) preserves the intended period.
        if default_period is not None and has_tus:
            for tu in tax_units.values():
                if not isinstance(tu, dict):
                    continue
                for vname in tracked_vars:
                    if vname in tu:
                        raw_v = tu[vname]
                        if not isinstance(raw_v, dict) and raw_v is not None:
                            tu[vname] = {default_period: raw_v}
        return

    has_tracked_axis = any(
        isinstance(axis, dict) and axis.get("name") in tracked_vars
        for group in situation.get("axes") or ()
        if isinstance(group, (list, tuple))
        for axis in group
    )
    has_tracked_unit_input = any(
        isinstance(tax_unit, dict) and any(v in tax_unit for v in tracked_vars)
        for tax_unit in tax_units.values()
    )
    if has_tracked_axis or has_tracked_unit_input:
        _complete_tax_units(situation, tax_units)
    record_or_build_unit_meta(situation, default_period, meta, merge_only=True)

    has_axis = any(
        isinstance(axis, dict) and axis.get("name") in public_vars
        for group in situation.get("axes") or ()
        if isinstance(group, (list, tuple))
        for axis in group
    )
    has_unit_input = any(
        isinstance(tax_unit, dict) and any(v in tax_unit for v in public_vars)
        for tax_unit in tax_units.values()
    )
    if (not has_axis and not has_unit_input) or len(tax_units) < 2:
        return

    for public_var, reported_var in OR_KICKER_CANONICAL_VARIABLES:
        _move_sparse_variable(
            situation,
            tax_units,
            default_period,
            public_var,
            reported_var,
            tax_benefit_system=tax_benefit_system,
            meta=meta,
        )


def resolve_buffered_or_kicker_years(
    sub_buf,
    *,
    pub_sub_buf=None,
    var_name=None,
    unit_order=None,
    unit_f32=None,
    unit_supplied=None,
    unit_public_origin=None,
    colliding_pub=None,
    n_units=None,
    existing_sim=None,
):
    """Resolve a SimulationBuilder input_buffer dict for an OR kicker variable
    into per-year arrays matching Core's key_period_size execution order,
    tiling unequal-length arrays and honoring pre-existing simulation inputs,
    joint public+companion buffers, per-unit period order, supplied-row
    provenance, and float32 provenance."""
    raw_entries = []
    raw_pub_entries = []
    target_count = 0
    candidate_years = set()
    for buf_idx, (bk, arr) in enumerate((sub_buf or {}).items()):
        ys = oregon_kicker_target_years(bk)
        if not ys:
            continue
        candidate_years.update(ys)
        bp = as_period(bk)
        raw_arr = np.asarray(arr)
        if raw_arr.ndim == 0:
            raw_arr = raw_arr.reshape(1)
        if len(raw_arr) > target_count:
            target_count = len(raw_arr)
        raw_entries.append((key_period_size(bp), buf_idx, bk, bp, ys, raw_arr))
    for buf_idx, (bk, arr) in enumerate((pub_sub_buf or {}).items()):
        ys = oregon_kicker_target_years(bk)
        if not ys:
            continue
        candidate_years.update(ys)
        bp = as_period(bk)
        raw_arr = np.asarray(arr)
        if raw_arr.ndim == 0:
            raw_arr = raw_arr.reshape(1)
        if len(raw_arr) > target_count:
            target_count = len(raw_arr)
        raw_pub_entries.append((key_period_size(bp), buf_idx, bk, bp, ys, raw_arr))

    if (not raw_entries and not raw_pub_entries) or target_count == 0:
        return {}

    sim_seed = {}
    if existing_sim is not None and var_name is not None:
        from policyengine_core.holders.helpers import get_stored_input

        eff_bn = getattr(existing_sim, "branch_name", "default")
        visible_bns = _visible_branch_names(existing_sim, eff_bn)
        pub_n = OR_REPORTED_TO_PUBLIC.get(var_name, var_name)
        rep_n = OR_REPORTED_INPUT_COMPANIONS.get(pub_n)
        pub_h = (
            existing_sim.get_holder(pub_n)
            if pub_n in existing_sim.tax_benefit_system.variables
            else None
        )
        rep_h = (
            existing_sim.get_holder(rep_n)
            if rep_n is not None and rep_n in existing_sim.tax_benefit_system.variables
            else None
        )
        for yr in candidate_years:
            ex = None
            for bn_v in visible_bns:
                if rep_h is not None:
                    ex = get_stored_input(rep_h, yr, bn_v)
                if ex is None and pub_h is not None:
                    ex = get_stored_input(pub_h, yr, bn_v)
                if ex is not None:
                    break
            if ex is not None and len(ex) > 0:
                ex_arr = np.array(ex, dtype=np.float32, copy=True)
                sim_seed[yr] = ex_arr
                if len(ex_arr) > target_count and len(ex_arr) % target_count == 0:
                    target_count = len(ex_arr)

    def _tile_entries(raw_list):
        out = []
        for ord_k, buf_idx, bk, bp, ys, raw_arr in raw_list:
            is_f32 = raw_arr.dtype == np.float32
            arr_f64 = raw_arr.astype(np.float64)
            if len(arr_f64) != target_count:
                if target_count % len(arr_f64) == 0:
                    arr_f64 = np.tile(arr_f64, target_count // len(arr_f64))
                else:
                    arr_f64 = np.resize(arr_f64, target_count)
            out.append((ord_k, buf_idx, bk, bp, ys, arr_f64, is_f32))
        out.sort(key=lambda item: (item[0], item[1]))
        return out

    entries = _tile_entries(raw_entries)
    pub_entries = _tile_entries(raw_pub_entries)

    def _row_supplied(check_vname, bk, row_idx):
        if not isinstance(unit_supplied, dict) or check_vname is None:
            return True
        sup_info = unit_supplied.get((check_vname, bk))
        if sup_info is None:
            return True
        rec_n, sup_idxs = sup_info
        return (row_idx % rec_n) in sup_idxs if rec_n > 0 else True

    # Split entries into per-row public-origin (Phase 1) and reported-origin
    # (Phase 2) so public-before-reported precedence holds per tax unit even
    # when resolving buffered inputs across builder reuse.
    pub_order_var = (
        OR_REPORTED_TO_PUBLIC.get(var_name, var_name) if var_name is not None else None
    )
    coll_list = (
        (colliding_pub or {}).get(var_name)
        if isinstance(colliding_pub, dict) and var_name is not None
        else None
    )
    has_any_pub_orig = (
        (isinstance(unit_public_origin, dict) and bool(unit_public_origin))
        or bool(coll_list)
        or bool(pub_entries)
    )
    if has_any_pub_orig:
        phase1_entries = list(pub_entries)
        phase2_entries = []
        if coll_list:
            coll_by_p = {}
            for cn_u, cu_idx, cpk, cval, cf32 in coll_list:
                cys = oregon_kicker_target_years(cpk)
                if not cys:
                    continue
                cbk = str(cpk)
                if cbk not in coll_by_p:
                    coll_by_p[cbk] = (
                        key_period_size(cpk),
                        -1 - len(coll_by_p),
                        cbk,
                        cpk,
                        cys,
                        np.full(
                            target_count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float64
                        ),
                        bool(cf32),
                    )
                c_arr = coll_by_p[cbk][5]
                c_num = float(_eval_numeric_input(cval))
                step = cn_u if cn_u > 0 else target_count
                for ci in range(cu_idx, target_count, step):
                    c_arr[ci] = c_num
            phase1_entries.extend(coll_by_p.values())
        for ord_k, buf_idx, bk, bp, ys, arr_f64, is_f32 in entries:
            pub_mask = np.array(
                [
                    _lookup_unit_pub(unit_public_origin, var_name, bk, i)
                    for i in range(target_count)
                ],
                dtype=bool,
            )
            if np.any(pub_mask):
                pub_arr = np.where(pub_mask, arr_f64, OR_MISSING_REPORTED_SENTINEL)
                phase1_entries.append((ord_k, buf_idx, bk, bp, ys, pub_arr, is_f32))
            if not np.all(pub_mask):
                rep_arr = np.where(pub_mask, OR_MISSING_REPORTED_SENTINEL, arr_f64)
                phase2_entries.append((ord_k, buf_idx, bk, bp, ys, rep_arr, is_f32))
        phase1_entries.sort(key=lambda item: (item[0], item[1]))
        phase2_entries.sort(key=lambda item: (item[0], item[1]))
        phase_entries_list = [
            (pub_order_var, phase1_entries),
            (var_name, phase2_entries),
        ]
    else:
        phase_entries_list = [(var_name, entries)]

    grouped = []
    for p_vname, p_entries in phase_entries_list:
        p_grouped = []
        for entry in p_entries:
            if p_grouped and p_grouped[-1][0] == entry[0]:
                p_grouped[-1][2].append(entry)
            else:
                p_grouped.append((entry[0], p_vname, [entry]))
        grouped.extend(p_grouped)

    resolved = {}
    for yr, ex_arr in sim_seed.items():
        if len(ex_arr) == target_count:
            resolved[yr] = ex_arr.copy()
        elif target_count % len(ex_arr) == 0:
            resolved[yr] = np.tile(ex_arr, target_count // len(ex_arr))

    for _ord_k, p_vname, group in grouped:
        if all(item[3].unit == YEAR for item in group):
            for _ok, _bi, bk, _bp, ys, arr, _f32 in group:
                yr = ys[0]
                if yr not in resolved:
                    resolved[yr] = np.full(
                        target_count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32
                    )
                for i in range(target_count):
                    if _bi >= 0 and not _row_supplied(p_vname, bk, i):
                        continue
                    val_i = float(arr[i])
                    if val_i > OR_MISSING_REPORTED_THRESHOLD:
                        resolved[yr][i] = np.float32(val_i)
            continue

        all_ys = set()
        for item in group:
            all_ys.update(item[4])
        per_yr = {
            yr: (
                resolved[yr].copy()
                if yr in resolved
                else np.full(
                    target_count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32
                )
            )
            for yr in all_ys
        }
        for i in range(target_count):
            if len(group) > 1 and unit_order is not None and p_vname is not None:
                ordered_group = sorted(
                    group,
                    key=lambda item: (
                        _lookup_unit_rank(
                            unit_order, p_vname, item[2], i, len(group) + item[1]
                        ),
                        item[1],
                    ),
                )
            else:
                ordered_group = group
            for _ok, _bi, bk, bp, ys, arr, arr_f32 in ordered_group:
                if _bi >= 0 and not _row_supplied(p_vname, bk, i):
                    continue
                if bp.unit == YEAR:
                    val_i = float(arr[i])
                    if val_i > OR_MISSING_REPORTED_THRESHOLD:
                        per_yr[ys[0]][i] = np.float32(val_i)
                    continue
                total_i = float(arr[i])
                if total_i <= OR_MISSING_REPORTED_THRESHOLD:
                    continue
                is_f32_i = arr_f32 or _lookup_unit_f32(unit_f32, p_vname, bk, i)
                known_vals = []
                missing_yrs = []
                for yr in ys:
                    cur_val = float(per_yr[yr][i])
                    if cur_val > OR_MISSING_REPORTED_THRESHOLD:
                        known_vals.append(float(np.float32(cur_val)))
                    else:
                        missing_yrs.append(yr)
                if not missing_yrs:
                    continue
                if known_vals and _matches_core_float_total(
                    total_i, known_vals, is_float32=is_f32_i
                ):
                    share_i = np.float32(0.0)
                else:
                    share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
                for yr in missing_yrs:
                    per_yr[yr][i] = share_i
        for yr in all_ys:
            resolved[yr] = per_yr[yr]
    return resolved


def _visible_branch_names(sim, eff_branch):
    """Return branch lookup order starting at nearest branch up to root."""
    bns = []
    if eff_branch and eff_branch != "default":
        bns.append(eff_branch)
    if sim is not None and hasattr(sim, "_get_visible_branch_names"):
        for bn in sim._get_visible_branch_names():
            if bn not in bns:
                bns.append(bn)
    if eff_branch and eff_branch not in bns:
        bns.append(eff_branch)
    if "default" not in bns:
        bns.append("default")
    return tuple(bns)


def _read_existing_or_companion_input_with_origin(
    holder, yr, eff_branch, count, *, own_branch_only=False
):
    """Read an existing stored input for ``yr`` from ``holder`` (or its public
    counterpart if ``holder`` has none) across visible branches (or only
    ``eff_branch`` when ``own_branch_only=True``) when its length matches
    ``count``, returning ``(array, from_public)``."""
    from policyengine_core.holders.helpers import get_stored_input

    sim = getattr(holder, "simulation", None)
    visible_bns = (
        (eff_branch,) if own_branch_only else _visible_branch_names(sim, eff_branch)
    )
    pub_name = OR_REPORTED_TO_PUBLIC.get(getattr(holder.variable, "name", None))
    pub_h = (
        sim.get_holder(pub_name)
        if sim is not None
        and pub_name is not None
        and pub_name in sim.tax_benefit_system.variables
        else None
    )
    for bn_v in visible_bns:
        pub_ex = get_stored_input(pub_h, yr, bn_v) if pub_h is not None else None
        ex = get_stored_input(holder, yr, bn_v)
        if pub_ex is not None and len(pub_ex) == count:
            if ex is not None and len(ex) == count:
                return ex, True
            return pub_ex, True
        if ex is not None and len(ex) == count:
            return ex, False
    return None, False


def _read_existing_or_companion_input(holder, yr, eff_branch, count):
    """Read an existing stored input for ``yr`` from ``holder`` (or its public
    counterpart if ``holder`` has none) across visible branches when its length
    matches ``count``."""
    arr, _from_pub = _read_existing_or_companion_input_with_origin(
        holder, yr, eff_branch, count
    )
    return arr


def _clear_public_or_for_years(holder, years, branch_name):
    """Clear public variable arrays shadowed by companion writes."""
    sim = getattr(holder, "simulation", None)
    v_name = getattr(holder.variable, "name", None)
    pub_name = OR_REPORTED_TO_PUBLIC.get(v_name)
    if (
        sim is None
        or pub_name is None
        or pub_name not in sim.tax_benefit_system.variables
    ):
        return
    pub_h = sim.get_holder(pub_name)
    if pub_h is None:
        return
    bns = (
        sim._get_visible_branch_names()
        if branch_name == getattr(sim, "branch_name", "default")
        else (branch_name,)
    )
    for yr in years:
        if hasattr(sim, "_drop_values_that_may_depend_on"):
            sim._drop_values_that_may_depend_on(pub_name, yr)
            sim._drop_values_that_may_depend_on(v_name, yr)
        for bn_v in bns:
            pub_h._delete_arrays(yr, bn_v)


def apply_or_reported_group_set_input(
    holder,
    period_items,
    branch_name,
    orig_h_set_input,
    *,
    unit_order=None,
    unit_f32=None,
    order_var_name=None,
    n_units=None,
):
    """Apply a same-size group of non-YEAR companion inputs in each tax unit's
    own declaration order with per-element float32 provenance."""
    from policyengine_core.errors import PeriodMismatchError
    from policyengine_core.holders.helpers import (
        _check_one_value_each,
        _drop_calculated_over_own_period,
        _selected_input_period,
        get_input_branch,
        get_stored_input,
        parse_boolean_input,
        refuse_on_read_only,
    )

    sim = getattr(holder, "simulation", None)
    refuse_on_read_only(sim, "set_input")
    eff_branch = get_input_branch(holder) if branch_name == "default" else branch_name
    written = OR_BUILD_WRITTEN_YEARS.get()
    v_name = order_var_name or holder.variable.name

    prepared = []
    all_years = []
    seen_years = set()
    count = None
    for buf_idx, (p_obj, raw_array) in enumerate(period_items):
        years = oregon_kicker_target_years(p_obj)
        if not years:
            continue
        evaluated = _eval_numeric_input(raw_array)
        parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
        total = holder._to_array(parsed_arr, validate_nan=True, divide=True)
        _check_one_value_each(holder, total)
        if count is None:
            count = len(total)
        arr_is_f32 = getattr(total, "dtype", None) == np.float32
        prepared.append(
            (buf_idx, p_obj, str(p_obj), years, total, arr_is_f32, raw_array)
        )
        for yr in years:
            if yr not in seen_years:
                seen_years.add(yr)
                all_years.append(yr)

    if not prepared or count is None:
        return

    existing_map = {}
    own_existing_map = {}
    from_pub_map = {}
    for yr in all_years:
        ex_arr, _vis_pub = _read_existing_or_companion_input_with_origin(
            holder, yr, eff_branch, count, own_branch_only=False
        )
        own_arr, own_pub = _read_existing_or_companion_input_with_origin(
            holder, yr, eff_branch, count, own_branch_only=True
        )
        existing_map[yr] = ex_arr
        own_existing_map[yr] = own_arr
        from_pub_map[yr] = _vis_pub
    per_yr_arrs = {
        yr: (
            np.array(existing_map[yr], dtype=np.float32, copy=True)
            if existing_map[yr] is not None
            else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
        )
        for yr in all_years
    }
    alloc_yr_arrs = {
        yr: (
            np.array(own_existing_map[yr], dtype=np.float32, copy=True)
            if own_existing_map[yr] is not None
            else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
        )
        for yr in all_years
    }
    yr_needs_write = {yr: own_existing_map[yr] is None for yr in all_years}
    yr_written_rows = {yr: set() for yr in all_years}

    for i in range(count):
        if len(prepared) > 1 and unit_order is not None:
            ordered = sorted(
                prepared,
                key=lambda item: (
                    _lookup_unit_rank(
                        unit_order, v_name, item[2], i, len(prepared) + item[0]
                    ),
                    item[0],
                ),
            )
        else:
            ordered = prepared
        for _bi, p_obj, bk, years, total, arr_is_f32, raw_array in ordered:
            total_i = float(total[i])
            if total_i <= OR_MISSING_REPORTED_THRESHOLD:
                continue
            for yr in years:
                yr_written_rows[yr].add(i)
            is_f32_i = arr_is_f32 or _lookup_unit_f32(unit_f32, v_name, bk, i)
            known_vals = []
            missing_yrs = []
            for yr in years:
                cur_val = float(alloc_yr_arrs[yr][i])
                if cur_val > OR_MISSING_REPORTED_THRESHOLD:
                    known_vals.append(float(np.float32(cur_val)))
                else:
                    missing_yrs.append(yr)
            if missing_yrs:
                if known_vals and _matches_core_float_total(
                    total_i, known_vals, is_float32=is_f32_i
                ):
                    share_i = np.float32(0.0)
                else:
                    share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
                for yr in missing_yrs:
                    alloc_yr_arrs[yr][i] = share_i
                    per_yr_arrs[yr][i] = share_i
                    yr_needs_write[yr] = True
            else:
                if not _matches_core_float_total(
                    total_i, known_vals, is_float32=is_f32_i
                ):
                    message = (
                        f"Inconsistent input for {holder.variable.name} at {p_obj}: "
                        f"{raw_array} != {sum(known_vals)}."
                    )
                    raise PeriodMismatchError(
                        holder.variable.name,
                        p_obj,
                        holder.variable.definition_period,
                        message,
                        input_index=i,
                    )

    defer_map = OR_BUILD_DEFER_CLEAR.get()
    if isinstance(written, dict):
        if isinstance(defer_map, dict):
            for yr in all_years:
                d_key = (id(holder), eff_branch, str(yr))
                prev_d = defer_map.get(d_key)
                defer_map[d_key] = (
                    holder,
                    yr,
                    eff_branch,
                    branch_name,
                    count,
                    (prev_d[5] if prev_d is not None else False) or from_pub_map[yr],
                )
        else:
            meta_now = OR_BUILD_UNIT_META.get() or {}
            decl_units = meta_now.get("declared_units") or {}
            for yr in all_years:
                prior_rows = written.get((id(holder), eff_branch, str(yr))) or set()
                keep_rows = prior_rows | yr_written_rows[yr]
                has_pub_yr = from_pub_map[yr]
                for i in range(count):
                    if (
                        i not in keep_rows
                        and (
                            has_pub_yr
                            or _is_unit_declared(decl_units, holder.variable.name, i)
                        )
                        and float(per_yr_arrs[yr][i]) > OR_MISSING_REPORTED_THRESHOLD
                    ):
                        per_yr_arrs[yr][i] = OR_MISSING_REPORTED_SENTINEL
                        yr_needs_write[yr] = True

    written_yrs = []
    for yr in all_years:
        if yr_needs_write[yr]:
            orig_h_set_input(holder, yr, per_yr_arrs[yr], branch_name=branch_name)
            written_yrs.append(yr)
        if isinstance(written, dict) and yr_written_rows[yr]:
            written.setdefault((id(holder), eff_branch, str(yr)), set()).update(
                yr_written_rows[yr]
            )
    if written_yrs:
        _clear_public_or_for_years(holder, written_yrs, branch_name)
    for _bi, p_obj, _bk, _ys, _tot, _f32, _raw in prepared:
        try:
            selected = _selected_input_period(holder.variable, p_obj)
            _drop_calculated_over_own_period(holder, selected, eff_branch)
        except Exception:
            pass


def apply_or_reported_set_input(
    holder,
    period,
    array,
    branch_name,
    orig_h_set_input,
):
    """Sentinel-aware set_input for OR reported companion variables.

    Preserves OR_MISSING_REPORTED_SENTINEL entries for omitted tax units while
    executing Core's exact YEAR overwrite and non-YEAR divide-by-period rules
    for supplied tax units.
    """
    from policyengine_core.errors import PeriodMismatchError
    from policyengine_core.holders.helpers import (
        _check_one_value_each,
        _drop_calculated_over_own_period,
        _selected_input_period,
        get_input_branch,
        get_stored_input,
        parse_boolean_input,
        refuse_on_read_only,
    )

    try:
        p_obj = as_period(period)
    except (ValueError, TypeError):
        return False
    if p_obj is None:
        return False

    sim = getattr(holder, "simulation", None)
    eff_branch = get_input_branch(holder) if branch_name == "default" else branch_name
    written = OR_BUILD_WRITTEN_YEARS.get()

    if p_obj.unit == YEAR and p_obj.size == 1:
        w_key = (id(holder), eff_branch, str(p_obj))
        if not isinstance(written, dict):
            return False
        prior_rows = written.get(w_key) or set()
        refuse_on_read_only(sim, "set_input")
        evaluated = _eval_numeric_input(array)
        parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
        incoming = holder._to_array(parsed_arr, validate_nan=True)
        _check_one_value_each(holder, incoming)
        supplied_rows = {
            i
            for i in range(len(incoming))
            if float(incoming[i]) > OR_MISSING_REPORTED_THRESHOLD
        }
        written[w_key] = prior_rows | supplied_rows
        existing, from_public = _read_existing_or_companion_input_with_origin(
            holder, p_obj, eff_branch, len(incoming)
        )
        if existing is None:
            orig_h_set_input(holder, p_obj, incoming, branch_name=branch_name)
            _clear_public_or_for_years(holder, [p_obj], branch_name)
            return True
        defer_map = OR_BUILD_DEFER_CLEAR.get()
        if isinstance(defer_map, dict):
            prev_d = defer_map.get(w_key)
            defer_map[w_key] = (
                holder,
                p_obj,
                eff_branch,
                branch_name,
                len(incoming),
                (prev_d[5] if prev_d is not None else False) or from_public,
            )
            merged = np.where(
                incoming > OR_MISSING_REPORTED_THRESHOLD, incoming, existing
            ).astype(holder.variable.dtype)
        else:
            meta_now = OR_BUILD_UNIT_META.get() or {}
            decl_units = meta_now.get("declared_units") or {}
            keep_existing_mask = np.zeros(len(incoming), dtype=bool)
            for idx_r in range(len(incoming)):
                if idx_r in prior_rows or (
                    not from_public
                    and not _is_unit_declared(decl_units, holder.variable.name, idx_r)
                ):
                    keep_existing_mask[idx_r] = True
            merged = np.where(
                incoming > OR_MISSING_REPORTED_THRESHOLD,
                incoming,
                np.where(keep_existing_mask, existing, incoming),
            ).astype(holder.variable.dtype)
        orig_h_set_input(holder, p_obj, merged, branch_name=branch_name)
        _clear_public_or_for_years(holder, [p_obj], branch_name)
        return True

    if p_obj.unit == YEAR:
        return False

    years = oregon_kicker_target_years(p_obj)
    if not years:
        return False

    refuse_on_read_only(sim, "set_input")
    raw_elem_f32 = (
        [_is_float32_input(x) for x in array]
        if isinstance(array, (list, tuple))
        else None
    )
    evaluated = _eval_numeric_input(array)
    parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
    total = holder._to_array(parsed_arr, validate_nan=True, divide=True)
    _check_one_value_each(holder, total)
    is_f32 = getattr(total, "dtype", None) == np.float32
    f32_mask = OR_BUILD_F32_MASK.get()
    count = len(total)

    existing_map = {}
    own_existing_map = {}
    from_pub_map = {}
    for yr in years:
        ex_arr, _vis_pub = _read_existing_or_companion_input_with_origin(
            holder, yr, eff_branch, count, own_branch_only=False
        )
        own_arr, own_pub = _read_existing_or_companion_input_with_origin(
            holder, yr, eff_branch, count, own_branch_only=True
        )
        existing_map[yr] = ex_arr
        own_existing_map[yr] = own_arr
        from_pub_map[yr] = _vis_pub
    per_yr_arrs = {
        yr: (
            np.array(existing_map[yr], dtype=np.float32, copy=True)
            if existing_map[yr] is not None
            else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
        )
        for yr in years
    }
    yr_needs_write = {yr: own_existing_map[yr] is None for yr in years}
    yr_written_rows = {yr: set() for yr in years}

    for i in range(count):
        total_i = float(total[i])
        if total_i <= OR_MISSING_REPORTED_THRESHOLD:
            continue
        for yr in years:
            yr_written_rows[yr].add(i)
        is_f32_i = (
            is_f32
            or (f32_mask is not None and i < len(f32_mask) and bool(f32_mask[i]))
            or (
                raw_elem_f32 is not None
                and i < len(raw_elem_f32)
                and bool(raw_elem_f32[i])
            )
        )
        known_vals = []
        missing_yrs = []
        for yr in years:
            ex = own_existing_map[yr]
            if ex is not None and float(ex[i]) > OR_MISSING_REPORTED_THRESHOLD:
                known_vals.append(float(np.float32(ex[i])))
            else:
                missing_yrs.append(yr)
        if missing_yrs:
            if known_vals and _matches_core_float_total(
                total_i, known_vals, is_float32=is_f32_i
            ):
                share_i = np.float32(0.0)
            else:
                share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
            for yr in missing_yrs:
                per_yr_arrs[yr][i] = share_i
                yr_needs_write[yr] = True
                yr_written_rows[yr].add(i)
        else:
            if not _matches_core_float_total(total_i, known_vals, is_float32=is_f32_i):
                message = (
                    f"Inconsistent input for {holder.variable.name} at {p_obj}: "
                    f"{array} != {sum(known_vals)}."
                )
                raise PeriodMismatchError(
                    holder.variable.name,
                    p_obj,
                    holder.variable.definition_period,
                    message,
                    input_index=i,
                )

    defer_map = OR_BUILD_DEFER_CLEAR.get()
    if isinstance(written, dict):
        if isinstance(defer_map, dict):
            for yr in years:
                d_key = (id(holder), eff_branch, str(yr))
                prev_d = defer_map.get(d_key)
                defer_map[d_key] = (
                    holder,
                    yr,
                    eff_branch,
                    branch_name,
                    count,
                    (prev_d[5] if prev_d is not None else False) or from_pub_map[yr],
                )
        else:
            meta_now = OR_BUILD_UNIT_META.get() or {}
            decl_units = meta_now.get("declared_units") or {}
            for yr in years:
                prior_rows = written.get((id(holder), eff_branch, str(yr))) or set()
                keep_rows = prior_rows | yr_written_rows[yr]
                has_pub_yr = from_pub_map[yr]
                for i in range(count):
                    if (
                        i not in keep_rows
                        and (
                            has_pub_yr
                            or _is_unit_declared(decl_units, holder.variable.name, i)
                        )
                        and float(per_yr_arrs[yr][i]) > OR_MISSING_REPORTED_THRESHOLD
                    ):
                        per_yr_arrs[yr][i] = OR_MISSING_REPORTED_SENTINEL
                        yr_needs_write[yr] = True

    written_yrs = []
    for yr in years:
        if yr_needs_write[yr]:
            orig_h_set_input(holder, yr, per_yr_arrs[yr], branch_name=branch_name)
            written_yrs.append(yr)
        if isinstance(written, dict) and yr_written_rows[yr]:
            written.setdefault((id(holder), eff_branch, str(yr)), set()).update(
                yr_written_rows[yr]
            )
    if written_yrs:
        _clear_public_or_for_years(holder, written_yrs, branch_name)
    try:
        selected = _selected_input_period(holder.variable, p_obj)
        _drop_calculated_over_own_period(holder, selected, eff_branch)
    except Exception:
        pass
    return True


def flush_deferred_or_omission_clears(holder, orig_h_set_input):
    """Clear omitted rows for declared/public-origin years once all groups finish."""
    defer_map = OR_BUILD_DEFER_CLEAR.get()
    written = OR_BUILD_WRITTEN_YEARS.get()
    if not isinstance(defer_map, dict) or not isinstance(written, dict):
        return
    meta_now = OR_BUILD_UNIT_META.get() or {}
    decl_units = meta_now.get("declared_units") or {}
    h_id = id(holder)
    keys = [k for k in defer_map if k[0] == h_id]
    cleared_yrs_by_branch = defaultdict(list)
    for k in keys:
        h_obj, yr, eff_branch, branch_name, count_c, has_pub_yr = defer_map.pop(k)
        keep_rows = written.get(k) or set()
        cur_arr = _read_existing_or_companion_input(h_obj, yr, eff_branch, count_c)
        if cur_arr is None:
            continue
        arr_f32 = np.array(cur_arr, dtype=np.float32, copy=True)
        changed = False
        for i in range(len(arr_f32)):
            if (
                i not in keep_rows
                and (
                    has_pub_yr or _is_unit_declared(decl_units, h_obj.variable.name, i)
                )
                and float(arr_f32[i]) > OR_MISSING_REPORTED_THRESHOLD
            ):
                arr_f32[i] = OR_MISSING_REPORTED_SENTINEL
                changed = True
        if changed:
            orig_h_set_input(h_obj, yr, arr_f32, branch_name=branch_name)
            cleared_yrs_by_branch[branch_name].append(yr)
    for bn_c, yrs_c in cleared_yrs_by_branch.items():
        _clear_public_or_for_years(holder, yrs_c, bn_c)


def apply_or_kicker_non_year_set_input(
    holder,
    period,
    array,
    branch_name,
    orig_h_set_input,
    rep_holder,
):
    """Consult companion reported inputs and clamp float32 dust on non-YEAR writes.

    Returns True if handled via annual writes, False to fall through to Core.
    """
    from policyengine_core.errors import PeriodMismatchError
    from policyengine_core.holders.helpers import (
        _check_one_value_each,
        get_input_branch,
        get_stored_input,
        parse_boolean_input,
        refuse_on_read_only,
    )

    try:
        p_obj = as_period(period)
    except (ValueError, TypeError):
        return False
    if p_obj is None or p_obj.unit == YEAR:
        return False
    years = oregon_kicker_target_years(p_obj)
    if not years:
        return False

    sim = getattr(holder, "simulation", None)
    eff_branch = get_input_branch(holder) if branch_name == "default" else branch_name
    pub_inputs = {}
    rep_inputs = {}
    has_companion_only = False
    has_any_known = False
    for yr in years:
        pub_in = get_stored_input(holder, yr, eff_branch)
        rep_in = (
            get_stored_input(rep_holder, yr, eff_branch)
            if rep_holder is not None
            else None
        )
        pub_inputs[yr] = pub_in
        rep_inputs[yr] = rep_in
        if pub_in is not None:
            has_any_known = True
        elif rep_in is not None:
            rep_arr = np.asarray(rep_in, dtype=np.float64)
            if np.any(rep_arr > OR_MISSING_REPORTED_THRESHOLD):
                has_companion_only = True
                has_any_known = True

    if not has_companion_only and not (len(years) > 1 and has_any_known):
        return False

    refuse_on_read_only(sim, "set_input")
    raw_elem_f32 = (
        [_is_float32_input(x) for x in array]
        if isinstance(array, (list, tuple))
        else None
    )
    evaluated = _eval_numeric_input(array)
    parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
    total = holder._to_array(parsed_arr, validate_nan=True, divide=True)
    _check_one_value_each(holder, total)

    is_f32 = getattr(total, "dtype", None) == np.float32
    f32_mask = OR_BUILD_F32_MASK.get()
    unit_f32 = (OR_BUILD_UNIT_META.get() or {}).get("unit_f32")
    bk_ny = str(p_obj)
    v_ny = holder.variable.name
    count = len(total)
    per_yr_arrs = {yr: np.empty(count, dtype=np.float32) for yr in years}
    yr_needs_write = {yr: False for yr in years}

    for i in range(count):
        known_vals = []
        known_map = {}
        missing_yrs = []
        for yr in years:
            pub_in = pub_inputs[yr]
            rep_in = rep_inputs[yr]
            if pub_in is not None:
                val = float(np.float32(pub_in[i]))
                known_vals.append(val)
                known_map[yr] = val
            elif (
                rep_in is not None and float(rep_in[i]) > OR_MISSING_REPORTED_THRESHOLD
            ):
                val = float(np.float32(rep_in[i]))
                known_vals.append(val)
                known_map[yr] = val
            else:
                missing_yrs.append(yr)

        total_i = float(total[i])
        is_f32_i = (
            is_f32
            or (f32_mask is not None and i < len(f32_mask) and bool(f32_mask[i]))
            or (
                raw_elem_f32 is not None
                and i < len(raw_elem_f32)
                and bool(raw_elem_f32[i])
            )
            or _lookup_unit_f32(unit_f32, v_ny, bk_ny, i)
        )
        if missing_yrs:
            if known_vals and _matches_core_float_total(
                total_i, known_vals, is_float32=is_f32_i
            ):
                share_i = np.float32(0.0)
            else:
                share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
            for yr in missing_yrs:
                per_yr_arrs[yr][i] = share_i
                yr_needs_write[yr] = True
            for yr, val in known_map.items():
                per_yr_arrs[yr][i] = np.float32(val)
                if pub_inputs[yr] is None:
                    yr_needs_write[yr] = True
        else:
            if not _matches_core_float_total(total_i, known_vals, is_float32=is_f32_i):
                message = (
                    f"Inconsistent input for {holder.variable.name} at {p_obj}: "
                    f"{array} != {sum(known_vals)}."
                )
                raise PeriodMismatchError(
                    holder.variable.name,
                    p_obj,
                    holder.variable.definition_period,
                    message,
                    input_index=i,
                )
            for yr, val in known_map.items():
                per_yr_arrs[yr][i] = np.float32(val)
                if pub_inputs[yr] is None:
                    yr_needs_write[yr] = True

    for yr in years:
        if yr_needs_write[yr]:
            orig_h_set_input(holder, yr, per_yr_arrs[yr], branch_name=branch_name)
    try:
        from policyengine_core.holders.helpers import (
            _drop_calculated_over_own_period,
            _selected_input_period,
        )

        selected = _selected_input_period(holder.variable, p_obj)
        _drop_calculated_over_own_period(holder, selected, eff_branch)
    except Exception:
        pass
    return True


_POP_SNAP_ATTRS = (
    "ids",
    "count",
    "_members_entity_id",
    "_members_position",
    "_members_role",
    "_ordered_members_map",
)


def _copy_snap_val(val):
    if hasattr(val, "copy"):
        if hasattr(val, "flags"):
            return ("arr", val.copy(), bool(val.flags.writeable))
        return ("copy", val.copy())
    if isinstance(val, list):
        return ("list", list(val))
    return ("raw", val)


def _restore_snap_val(entry):
    kind = entry[0]
    if kind == "arr":
        arr = entry[1].copy()
        if not entry[2] and hasattr(arr, "setflags"):
            arr.setflags(write=False)
        return arr
    if kind == "copy":
        return entry[1].copy()
    if kind == "list":
        return list(entry[1])
    return entry[1]


def install_or_disk_backup_hook():
    """Wrap OnDiskStorage.put once to lazily back up overwritten pre-existing
    disk files during snapshotted builds without upfront disk reads."""
    from functools import wraps

    from policyengine_core.data_storage import on_disk_storage as _ods_mod

    ods_cls = _ods_mod.OnDiskStorage
    orig_put = ods_cls.put
    if getattr(orig_put, "_or_lazy_disk_backup", False):
        return

    @wraps(orig_put)
    def wrapped_ods_put(
        self,
        value,
        period,
        branch_name="default",
        derived=False,
        sequence_number=None,
    ):
        backup_map = OR_DISK_BACKUP.get()
        track_entry = None
        before_files = None
        if backup_map is not None:
            entry = backup_map.get(id(self))
            if entry is not None:
                preexisting_paths, backed_up, build_created, allowed_bns = entry
                if branch_name in allowed_bns:
                    track_entry = entry
                    before_files = set(getattr(self, "_files", {}).values())
                    cand = None
                    try:
                        p_eff = (
                            as_period(ETERNITY)
                            if self.is_eternal
                            else as_period(period)
                        )
                    except (ValueError, TypeError):
                        p_eff = None
                    if p_eff is not None:
                        fn = f"{branch_name}_{p_eff}"
                        cur_ep = _ods_mod._epoch()
                        own_ep = getattr(self, "_own_epoch", None)
                        own_paths = getattr(self, "_own_paths", {})
                        if own_ep == cur_ep and fn in own_paths:
                            cand = own_paths[fn]
                        else:
                            br, sep, pstr = fn.rpartition("_")
                            portable = f"{br}{sep}{pstr.replace(':', ';')}"
                            cand = os.path.join(self.storage_dir, portable) + ".npy"
                            fam = getattr(self, "_family_files", ())
                            rest = getattr(self, "_restored_paths", ())
                            fls = getattr(self, "_files", {}).values()
                            stale_ep = own_ep != cur_ep
                            if (
                                cand in fam
                                or self._writes_only_new_files()
                                or (stale_ep and (cand in rest or cand in fls))
                            ):
                                cand = None
                    if (
                        cand is not None
                        and cand in preexisting_paths
                        and cand not in backed_up
                    ):
                        backed_up[cand] = np.load(cand)
        res = orig_put(
            self,
            value,
            period,
            branch_name=branch_name,
            derived=derived,
            sequence_number=sequence_number,
        )
        if track_entry is not None and before_files is not None:
            after_files = set(getattr(self, "_files", {}).values())
            new_paths = after_files - before_files
            if new_paths:
                track_entry[2].update(new_paths)
        return res

    wrapped_ods_put._or_lazy_disk_backup = True
    ods_cls.put = wrapped_ods_put


def _list_existing_storage_paths(storage_dir):
    paths = set()
    if not storage_dir:
        return paths
    for sub in (storage_dir, os.path.join(storage_dir, "replaced")):
        try:
            for fname in os.listdir(sub):
                paths.add(os.path.join(sub, fname))
        except FileNotFoundError:
            pass
    return paths


def snapshot_or_build_simulation(simulation, disk_backup_map=None):
    """Capture complete mutable state of ``simulation`` for atomic rollback."""
    if simulation is None:
        return None
    pop_snaps = {}
    for pop_key, pop in simulation.populations.items():
        pop_attrs = {}
        for attr in _POP_SNAP_ATTRS:
            if attr in pop.__dict__:
                pop_attrs[attr] = (True, _copy_snap_val(pop.__dict__[attr]))
            else:
                pop_attrs[attr] = (False, None)
        holder_snaps = {}
        for h_name, sh in pop._holders.items():
            ms = getattr(sh, "_memory_storage", None)
            if ms is not None:
                has_shared = "_shared" in ms.__dict__
                shared_snap = set(ms.__dict__["_shared"]) if has_shared else None
                arr_snap = {}
                for k, v in ms._arrays.items():
                    is_shared_k = bool(shared_snap is not None and k in shared_snap)
                    if isinstance(v, np.ndarray):
                        was_w = bool(v.flags.writeable)
                        arr_snap[k] = (v, v.copy(), was_w, is_shared_k)
                    elif hasattr(v, "copy"):
                        arr_snap[k] = (v, v.copy(), True, is_shared_k)
                    else:
                        arr_snap[k] = (v, v, True, is_shared_k)
                has_inputs = "_inputs" in ms.__dict__
                inputs_snap = set(ms.__dict__["_inputs"]) if has_inputs else None
                seqs_snap = dict(getattr(ms, "_sequence_numbers", {}))
                ms_snap = (
                    arr_snap,
                    seqs_snap,
                    has_inputs,
                    inputs_snap,
                    has_shared,
                    shared_snap,
                )
            else:
                ms_snap = None
            ds = getattr(sh, "_disk_storage", None)
            if ds is not None:
                ds_files = dict(getattr(ds, "_files", {}))
                ds_enums = dict(getattr(ds, "_enums", {}))
                ds_derived = set(getattr(ds, "_derived", ()))
                ds_seqs = dict(getattr(ds, "_sequence_numbers", {}))
                ds_own = dict(getattr(ds, "_own_paths", {}))
                ds_own_epoch = getattr(ds, "_own_epoch", None)
                ds_family = set(getattr(ds, "_family_files", ()))
                ds_restored = set(getattr(ds, "_restored_paths", ()))
                ds_preexisting = (
                    set(ds_family)
                    | set(ds_files.values())
                    | set(ds_restored)
                    | set(ds_own.values())
                    | _list_existing_storage_paths(getattr(ds, "storage_dir", None))
                )
                sim_bn_snap = getattr(simulation, "branch_name", "default")
                if disk_backup_map is not None:
                    if id(ds) not in disk_backup_map:
                        disk_backup_map[id(ds)] = (
                            ds_preexisting,
                            {},
                            set(),
                            {sim_bn_snap},
                        )
                    else:
                        disk_backup_map[id(ds)][3].add(sim_bn_snap)
                    ds_backed_up = disk_backup_map[id(ds)][1]
                    ds_build_created = disk_backup_map[id(ds)][2]
                else:
                    ds_backed_up = {}
                    ds_build_created = set()
                ds_has_inputs = "_inputs" in ds.__dict__
                ds_inputs = set(ds.__dict__["_inputs"]) if ds_has_inputs else None
                ds_snap = (
                    ds_files,
                    ds_enums,
                    ds_derived,
                    ds_seqs,
                    ds_own,
                    ds_own_epoch,
                    ds_family,
                    ds_restored,
                    ds_preexisting,
                    ds_backed_up,
                    ds_build_created,
                    ds_has_inputs,
                    ds_inputs,
                )
            else:
                ds_snap = None
            uis_has = "_user_input_storage" in sh.__dict__
            uis_snap = dict(sh.__dict__["_user_input_storage"]) if uis_has else None
            ltss_has = "_ltss_set_inputs" in sh.__dict__
            ltss_snap = sh.__dict__["_ltss_set_inputs"] if ltss_has else None
            holder_snaps[h_name] = (
                sh,
                ms_snap,
                ds_snap,
                uis_has,
                uis_snap,
                ltss_has,
                ltss_snap,
            )
        pop_snaps[pop_key] = (pop, pop_attrs, holder_snaps)

    prev_uik = getattr(simulation, "_user_input_keys", None)
    prev_sh = getattr(simulation, "_store_history", None)
    prev_rc = getattr(simulation, "_ltss_csra_resolved_cache", None)
    sim_extra_attrs = {}
    for attr_name, deep_copy in (
        ("start_instant", False),
        ("macro_cache_read", False),
        ("input_variables", True),
        ("_inputs_from_dataset", False),
        ("_ltss_init_done", False),
        ("_ltss_builder_input", True),
        ("_ltss_builder_default_period", False),
        ("situation_input", True),
    ):
        if attr_name in simulation.__dict__:
            raw_val = simulation.__dict__[attr_name]
            sim_extra_attrs[attr_name] = (
                True,
                copy.deepcopy(raw_val) if deep_copy else raw_val,
            )
        else:
            sim_extra_attrs[attr_name] = (False, None)
    return (
        pop_snaps,
        dict(getattr(simulation, "_fast_cache", {})),
        getattr(simulation, "_input_epoch", 0),
        getattr(simulation, "_inputs_set", 0),
        set(prev_uik) if prev_uik is not None else None,
        prev_sh.copy() if hasattr(prev_sh, "copy") else None,
        getattr(simulation, "has_axes", False),
        getattr(simulation, "_ltss_csra_del_epoch", 0),
        dict(prev_rc) if isinstance(prev_rc, dict) else None,
        sim_extra_attrs,
    )


def _arrays_equal_safe(a, b):
    if a.shape != b.shape or a.dtype != b.dtype:
        return False
    try:
        if np.issubdtype(a.dtype, np.floating) or np.issubdtype(
            a.dtype, np.complexfloating
        ):
            return bool(np.array_equal(a, b, equal_nan=True))
        return bool(np.array_equal(a, b))
    except Exception:
        return False


def restore_or_build_simulation(simulation, snapshot):
    """Restore ``simulation`` to the exact state captured before a failed build."""
    if simulation is None or snapshot is None:
        return
    from policyengine_core.data_storage import on_disk_storage as _ods_mod

    (
        pop_snaps,
        prev_fc,
        prev_ep,
        prev_is,
        prev_uik,
        prev_sh,
        prev_has_axes,
        prev_del_ep,
        prev_rc,
        sim_extra_attrs,
    ) = snapshot
    restore_err = None
    for pop_key, (pop, pop_attrs, holder_snaps) in pop_snaps.items():
        for attr, (had_attr, val_entry) in pop_attrs.items():
            if had_attr:
                pop.__dict__[attr] = _restore_snap_val(val_entry)
            else:
                pop.__dict__.pop(attr, None)
        for h_name in list(pop._holders):
            if h_name not in holder_snaps:
                del pop._holders[h_name]
        for h_name, (
            sh,
            ms_snap,
            ds_snap,
            uis_has,
            uis_snap,
            ltss_has,
            ltss_snap,
        ) in holder_snaps.items():
            pop._holders[h_name] = sh
            ms = getattr(sh, "_memory_storage", None)
            if ms is not None and ms_snap is not None:
                sim_bn_ms = getattr(simulation, "branch_name", "default")
                (
                    arr_snap,
                    seqs_snap,
                    has_inputs,
                    inputs_snap,
                    has_shared,
                    shared_snap,
                ) = ms_snap
                other_ms_arrs = {
                    k: v
                    for k, v in ms._arrays.items()
                    if not (isinstance(k, str) and k.split(":", 1)[0] == sim_bn_ms)
                    and k not in arr_snap
                }
                other_ms_seqs = {
                    k: v
                    for k, v in getattr(ms, "_sequence_numbers", {}).items()
                    if not (isinstance(k, str) and k.split(":", 1)[0] == sim_bn_ms)
                    and k not in seqs_snap
                }
                other_ms_inputs = (
                    {
                        k
                        for k in ms.__dict__.get("_inputs", ())
                        if not (isinstance(k, str) and k.split(":", 1)[0] == sim_bn_ms)
                    }
                    if "_inputs" in ms.__dict__
                    else set()
                )
                other_ms_shared = (
                    {
                        k
                        for k in ms.__dict__.get("_shared", ())
                        if not (isinstance(k, str) and k.split(":", 1)[0] == sim_bn_ms)
                    }
                    if "_shared" in ms.__dict__
                    else set()
                )
                ms._arrays.clear()
                for k, (orig_v, saved_v, was_w, _is_shared_k) in arr_snap.items():
                    if isinstance(orig_v, np.ndarray) and isinstance(
                        saved_v, np.ndarray
                    ):
                        if _arrays_equal_safe(orig_v, saved_v):
                            if bool(orig_v.flags.writeable) != was_w:
                                try:
                                    orig_v.setflags(write=was_w)
                                except Exception:
                                    pass
                            ms._arrays[k] = orig_v
                        else:
                            try:
                                if not orig_v.flags.writeable:
                                    orig_v.setflags(write=True)
                                orig_v[...] = saved_v
                                if not was_w:
                                    orig_v.setflags(write=False)
                                ms._arrays[k] = orig_v
                            except Exception:
                                arr_c = saved_v.copy()
                                if not was_w:
                                    arr_c.setflags(write=False)
                                ms._arrays[k] = arr_c
                    else:
                        ms._arrays[k] = saved_v
                ms._arrays.update(other_ms_arrs)
                if hasattr(ms, "_sequence_numbers"):
                    ms._sequence_numbers = {**seqs_snap, **other_ms_seqs}
                if has_inputs:
                    ms.__dict__["_inputs"] = set(inputs_snap) | other_ms_inputs
                elif other_ms_inputs:
                    ms.__dict__["_inputs"] = other_ms_inputs
                else:
                    ms.__dict__.pop("_inputs", None)
                if has_shared:
                    ms.__dict__["_shared"] = set(shared_snap) | other_ms_shared
                elif other_ms_shared:
                    ms.__dict__["_shared"] = other_ms_shared
                else:
                    ms.__dict__.pop("_shared", None)
            ds = getattr(sh, "_disk_storage", None)
            if ds is not None:
                if ds_snap is None:
                    for new_path in set(getattr(ds, "_family_files", ())):
                        try:
                            os.unlink(new_path)
                        except OSError:
                            pass
                    for bn_c in {bn for bn, _ in ds.get_known_branch_periods()}:
                        ds.delete(branch_name=bn_c)
                    sh._disk_storage = None
                else:
                    (
                        ds_files,
                        ds_enums,
                        ds_derived,
                        ds_seqs,
                        ds_own,
                        ds_own_epoch,
                        ds_family,
                        ds_restored,
                        ds_preexisting,
                        ds_backed_up,
                        ds_build_created,
                        ds_has_inputs,
                        ds_inputs,
                    ) = ds_snap
                    sim_bn_rb = getattr(simulation, "branch_name", "default")
                    created_paths = ds_build_created - ds_preexisting
                    for new_path in created_paths:
                        try:
                            os.unlink(new_path)
                        except OSError:
                            pass
                    other_files = {
                        k: v
                        for k, v in getattr(ds, "_files", {}).items()
                        if not (isinstance(k, str) and k.rsplit("_", 1)[0] == sim_bn_rb)
                        and k not in ds_files
                    }
                    other_paths = set(other_files.values())
                    other_enums = {
                        k: v
                        for k, v in getattr(ds, "_enums", {}).items()
                        if k in other_paths and k not in ds_enums
                    }
                    other_derived = {
                        k
                        for k in getattr(ds, "_derived", ())
                        if not (isinstance(k, str) and k.rsplit("_", 1)[0] == sim_bn_rb)
                    }
                    other_seqs = {
                        k: v
                        for k, v in getattr(ds, "_sequence_numbers", {}).items()
                        if not (isinstance(k, str) and k.rsplit("_", 1)[0] == sim_bn_rb)
                        and k not in ds_seqs
                    }
                    other_inputs = (
                        {
                            k
                            for k in ds.__dict__.get("_inputs", ())
                            if not (
                                isinstance(k, str) and k.rsplit("_", 1)[0] == sim_bn_rb
                            )
                        }
                        if "_inputs" in ds.__dict__
                        else set()
                    )
                    other_own = {
                        k: v
                        for k, v in getattr(ds, "_own_paths", {}).items()
                        if not (isinstance(k, str) and k.rsplit("_", 1)[0] == sim_bn_rb)
                    }
                    ds._files = {**ds_files, **other_files}
                    ds._enums = {**ds_enums, **other_enums}
                    ds._derived = set(ds_derived) | other_derived
                    ds._sequence_numbers = {**ds_seqs, **other_seqs}
                    if hasattr(ds, "_restored_paths"):
                        ds._restored_paths.clear()
                        ds._restored_paths.update(ds_restored)
                    cur_ep = _ods_mod._epoch()
                    same_epoch = ds_own_epoch == cur_ep
                    if same_epoch:
                        ds._own_paths = {**ds_own, **other_own}
                        ds._own_epoch = ds_own_epoch
                        if hasattr(ds, "_family_files"):
                            ds._family_files.clear()
                            ds._family_files.update(ds_family | other_paths)
                        for path_o, old_raw in ds_backed_up.items():
                            try:
                                np.save(path_o, old_raw)
                            except Exception as exc:
                                if restore_err is None:
                                    restore_err = exc
                    else:
                        new_own_paths = dict(other_own)
                        extra_priv_paths = set()
                        for path_o, old_raw in ds_backed_up.items():
                            priv_path = os.path.join(
                                ds.storage_dir,
                                f"_or_rb_{uuid.uuid4().hex}.npy",
                            )
                            try:
                                os.makedirs(ds.storage_dir, exist_ok=True)
                                np.save(priv_path, old_raw)
                            except Exception as exc:
                                if restore_err is None:
                                    restore_err = exc
                                continue
                            extra_priv_paths.add(priv_path)
                            for fk, fv in list(ds._files.items()):
                                if (
                                    isinstance(fk, str)
                                    and fk.rsplit("_", 1)[0] == sim_bn_rb
                                    and fv == path_o
                                ):
                                    ds._files[fk] = priv_path
                                    new_own_paths[fk] = priv_path
                        ds._own_paths = new_own_paths
                        ds._own_epoch = cur_ep
                        if hasattr(ds, "_family_files"):
                            ds._family_files.clear()
                            ds._family_files.update(
                                ds_family
                                | set(ds_files.values())
                                | ds_restored
                                | other_paths
                                | extra_priv_paths
                            )
                    if ds_has_inputs:
                        ds.__dict__["_inputs"] = set(ds_inputs) | other_inputs
                    elif other_inputs:
                        ds.__dict__["_inputs"] = other_inputs
                    else:
                        ds.__dict__.pop("_inputs", None)
            if uis_has:
                sh.__dict__["_user_input_storage"] = dict(uis_snap)
            else:
                sh.__dict__.pop("_user_input_storage", None)
            if ltss_has:
                sh.__dict__["_ltss_set_inputs"] = ltss_snap
            else:
                sh.__dict__.pop("_ltss_set_inputs", None)

    if prev_uik is not None and hasattr(simulation, "_user_input_keys"):
        simulation._user_input_keys.clear()
        simulation._user_input_keys.update(prev_uik)
    if prev_sh is not None and hasattr(simulation, "_store_history"):
        simulation._store_history = prev_sh
    if hasattr(simulation, "_fast_cache"):
        simulation._fast_cache = dict(prev_fc)
    if hasattr(simulation, "_input_epoch"):
        simulation._input_epoch = prev_ep
    if hasattr(simulation, "_inputs_set"):
        simulation._inputs_set = prev_is
    simulation.has_axes = prev_has_axes
    if "_ltss_csra_del_epoch" in simulation.__dict__:
        simulation._ltss_csra_del_epoch = prev_del_ep
    if prev_rc is not None and isinstance(
        getattr(simulation, "_ltss_csra_resolved_cache", None), dict
    ):
        simulation._ltss_csra_resolved_cache.clear()
        simulation._ltss_csra_resolved_cache.update(prev_rc)
    for attr_name, (had_attr, saved_val) in sim_extra_attrs.items():
        if had_attr:
            simulation.__dict__[attr_name] = (
                copy.deepcopy(saved_val)
                if isinstance(saved_val, (dict, list))
                else saved_val
            )
        else:
            simulation.__dict__.pop(attr_name, None)
    if restore_err is not None:
        raise restore_err


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
    return None
