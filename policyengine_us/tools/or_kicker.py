from collections import defaultdict
from contextvars import ContextVar
import math

import numpy as np
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import (
    DAY,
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
OR_BUILD_UNIT_META = ContextVar("OR_BUILD_UNIT_META", default=None)
OR_BUILD_F32_MASK = ContextVar("OR_BUILD_F32_MASK", default=None)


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
    retained_ids = meta.get("retained_ids")
    cand_map = (
        {str(eid): idx for idx, eid in enumerate(retained_ids)}
        if isinstance(retained_ids, (list, tuple)) and retained_ids
        else {}
    )
    use_retained = bool(cand_map) and any(str(uid) in cand_map for uid in tax_units)
    if use_retained:
        used_slots = {cand_map[str(uid)] for uid in tax_units if str(uid) in cand_map}
        n_u = max(len(retained_ids), len(tax_units))
        free_slots = iter(i for i in range(n_u) if i not in used_slots)
    else:
        n_u = len(tax_units) if has_tus else 1
        free_slots = iter(())
    meta["n_units"] = n_u
    tracked_vars = set(OR_REPORTED_INPUT_COMPANIONS) | set(
        OR_REPORTED_INPUT_COMPANIONS.values()
    )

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

    for raw_idx, (uid, tax_unit) in enumerate(tax_units.items()):
        if use_retained:
            unit_idx = (
                cand_map[str(uid)]
                if str(uid) in cand_map
                else next(free_slots, raw_idx)
            )
        else:
            unit_idx = raw_idx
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
                    declared_units.setdefault(tname, set()).add(unit_idx)
                    if not merge_only and (tname, unit_idx) not in cleared_order:
                        cleared_order.add((tname, unit_idx))
                        for (vn, _bk), (rec_n, rmap) in list(unit_order.items()):
                            if vn == tname and rec_n == n_u:
                                rmap.pop(unit_idx, None)
                    next_rank = _next_rank_for(tname, unit_idx)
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
                        _set_order(tname, bk, unit_idx, next_rank)
                        next_rank += 1
                        _set_f32(tname, bk, unit_idx, _is_float32_input(v))
                        _mark_supplied(tname, bk, unit_idx)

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
                    _set_order(tname, bk, idx_key, _next_rank_for(tname, idx_key))
                    _set_f32(tname, bk, idx_key, ax_is_f32)
                    _mark_supplied(tname, bk, idx_key)


def _move_sparse_variable(
    situation,
    tax_units,
    default_period,
    public_var,
    reported_var,
    tax_benefit_system=None,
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
        return

    pub_origin = (OR_BUILD_UNIT_META.get() or {}).setdefault(
        "public_origin_keys", set()
    )

    def _merge_moved_into_existing_rep(existing_rep, moved_dict):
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
                canon = str(k)
            if canon in existing_canon:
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
            pub_origin.add((reported_var, canon))

    def _record_pub_origin(moved_dict):
        for k in moved_dict:
            try:
                pk = as_period(k)
                canon = str(pk) if pk is not None else str(k)
            except (ValueError, TypeError):
                canon = str(k)
            pub_origin.add((reported_var, canon))

    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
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
            if kept:
                tax_unit[public_var] = kept
            else:
                del tax_unit[public_var]
            if isinstance(existing_rep, dict):
                _merge_moved_into_existing_rep(existing_rep, moved)
            elif existing_rep is None:
                tax_unit[reported_var] = moved
                _record_pub_origin(moved)
            else:
                merged_rep = dict(moved)
                _record_pub_origin(moved)
                merged_rep[default_period] = existing_rep
                tax_unit[reported_var] = merged_rep
        elif raw_reports is not None:
            if (
                default_period is not None
                and oregon_kicker_target_years(default_period) is not None
            ):
                del tax_unit[public_var]
                existing_rep = tax_unit.get(reported_var)
                if isinstance(existing_rep, dict):
                    _merge_moved_into_existing_rep(
                        existing_rep, {default_period: raw_reports}
                    )
                elif existing_rep is None:
                    tax_unit[reported_var] = {default_period: raw_reports}
                    _record_pub_origin({default_period: raw_reports})
                else:
                    tax_unit[reported_var] = {default_period: existing_rep}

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
                    ax_copy = dict(axis)
                    ax_copy["name"] = reported_var
                    _record_pub_origin({ax_eff_p: True})
                    new_group.append(ax_copy)
                else:
                    new_group.append(axis)
            new_axes.append(new_group)
        situation["axes"] = new_axes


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
    meta = OR_BUILD_UNIT_META.get()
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
        )


def resolve_buffered_or_kicker_years(
    sub_buf,
    *,
    var_name=None,
    unit_order=None,
    unit_f32=None,
    unit_supplied=None,
    n_units=None,
    existing_sim=None,
):
    """Resolve a SimulationBuilder input_buffer dict for an OR kicker variable
    into per-year arrays matching Core's key_period_size execution order,
    tiling unequal-length arrays and honoring pre-existing simulation inputs,
    per-unit period order, supplied-row provenance, and float32 provenance."""
    raw_entries = []
    target_count = 0
    candidate_years = set()
    for buf_idx, (bk, arr) in enumerate(sub_buf.items()):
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

    if not raw_entries or target_count == 0:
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

    entries = []
    for ord_k, buf_idx, bk, bp, ys, raw_arr in raw_entries:
        is_f32 = raw_arr.dtype == np.float32
        arr_f64 = raw_arr.astype(np.float64)
        if len(arr_f64) != target_count:
            if target_count % len(arr_f64) == 0:
                arr_f64 = np.tile(arr_f64, target_count // len(arr_f64))
            else:
                arr_f64 = np.resize(arr_f64, target_count)
        entries.append((ord_k, buf_idx, bk, bp, ys, arr_f64, is_f32))

    entries.sort(key=lambda item: (item[0], item[1]))

    def _row_supplied(bk, row_idx):
        if not isinstance(unit_supplied, dict) or var_name is None:
            return True
        sup_info = unit_supplied.get((var_name, bk))
        if sup_info is None:
            return True
        rec_n, sup_idxs = sup_info
        return (row_idx % rec_n) in sup_idxs if rec_n > 0 else True

    # Group entries by key_period_size so equal-size periods respect each
    # tax unit's own declaration order.
    grouped = []
    for entry in entries:
        if grouped and grouped[-1][0] == entry[0]:
            grouped[-1][1].append(entry)
        else:
            grouped.append((entry[0], [entry]))

    resolved = {}
    for yr, ex_arr in sim_seed.items():
        if len(ex_arr) == target_count:
            resolved[yr] = ex_arr.copy()
        elif target_count % len(ex_arr) == 0:
            resolved[yr] = np.tile(ex_arr, target_count // len(ex_arr))

    for _ord_k, group in grouped:
        if all(item[3].unit == YEAR for item in group):
            for _ok, _bi, bk, _bp, ys, arr, _f32 in group:
                yr = ys[0]
                if yr not in resolved:
                    resolved[yr] = np.full(
                        target_count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32
                    )
                for i in range(target_count):
                    if not _row_supplied(bk, i):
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
            if len(group) > 1 and unit_order is not None and var_name is not None:
                ordered_group = sorted(
                    group,
                    key=lambda item: (
                        _lookup_unit_rank(
                            unit_order, var_name, item[2], i, len(group) + item[1]
                        ),
                        item[1],
                    ),
                )
            else:
                ordered_group = group
            for _ok, _bi, bk, bp, ys, arr, arr_f32 in ordered_group:
                if not _row_supplied(bk, i):
                    continue
                if bp.unit == YEAR:
                    val_i = float(arr[i])
                    if val_i > OR_MISSING_REPORTED_THRESHOLD:
                        per_yr[ys[0]][i] = np.float32(val_i)
                    continue
                total_i = float(arr[i])
                if total_i <= OR_MISSING_REPORTED_THRESHOLD:
                    continue
                is_f32_i = arr_f32 or _lookup_unit_f32(unit_f32, var_name, bk, i)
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


def _read_existing_or_companion_input(holder, yr, eff_branch, count):
    """Read an existing stored input for ``yr`` from ``holder`` (or its public
    counterpart if ``holder`` has none) across visible branches when its length
    matches ``count``."""
    from policyengine_core.holders.helpers import get_stored_input

    sim = getattr(holder, "simulation", None)
    visible_bns = _visible_branch_names(sim, eff_branch)
    pub_name = OR_REPORTED_TO_PUBLIC.get(getattr(holder.variable, "name", None))
    pub_h = (
        sim.get_holder(pub_name)
        if sim is not None
        and pub_name is not None
        and pub_name in sim.tax_benefit_system.variables
        else None
    )
    for bn_v in visible_bns:
        ex = get_stored_input(holder, yr, bn_v)
        if ex is not None and len(ex) == count:
            return ex
        if pub_h is not None:
            pub_ex = get_stored_input(pub_h, yr, bn_v)
            if pub_ex is not None and len(pub_ex) == count:
                return pub_ex
    return None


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
    v_name = holder.variable.name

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

    existing_map = {
        yr: _read_existing_or_companion_input(holder, yr, eff_branch, count)
        for yr in all_years
    }
    per_yr_arrs = {
        yr: (
            np.array(existing_map[yr], dtype=np.float32, copy=True)
            if existing_map[yr] is not None
            else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
        )
        for yr in all_years
    }
    yr_needs_write = {yr: existing_map[yr] is None for yr in all_years}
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
                cur_val = float(per_yr_arrs[yr][i])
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

    if isinstance(written, dict):
        meta_now = OR_BUILD_UNIT_META.get() or {}
        decl_for_var = (meta_now.get("declared_units") or {}).get(
            holder.variable.name, set()
        )
        pub_name = OR_REPORTED_TO_PUBLIC.get(holder.variable.name)
        pub_h = (
            sim.get_holder(pub_name)
            if sim is not None and pub_name is not None
            else None
        )
        for yr in all_years:
            prior_rows = written.get((id(holder), eff_branch, str(yr))) or set()
            keep_rows = prior_rows | yr_written_rows[yr]
            has_pub_yr = (
                pub_h is not None
                and get_stored_input(pub_h, yr, eff_branch) is not None
            )
            for i in range(count):
                if (
                    i not in keep_rows
                    and (has_pub_yr or i in decl_for_var)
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
        prior_rows = written.get(w_key)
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
        if not prior_rows:
            written[w_key] = set(supplied_rows)
            orig_h_set_input(holder, p_obj, incoming, branch_name=branch_name)
            _clear_public_or_for_years(holder, [p_obj], branch_name)
            return True
        written[w_key] = prior_rows | supplied_rows
        existing = _read_existing_or_companion_input(
            holder, p_obj, eff_branch, len(incoming)
        )
        if existing is None:
            orig_h_set_input(holder, p_obj, incoming, branch_name=branch_name)
            _clear_public_or_for_years(holder, [p_obj], branch_name)
            return True
        keep_existing_mask = np.zeros(len(incoming), dtype=bool)
        for idx_r in prior_rows:
            if 0 <= idx_r < len(incoming):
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

    existing_map = {
        yr: _read_existing_or_companion_input(holder, yr, eff_branch, count)
        for yr in years
    }
    per_yr_arrs = {
        yr: (
            np.array(existing_map[yr], dtype=np.float32, copy=True)
            if existing_map[yr] is not None
            else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
        )
        for yr in years
    }
    yr_needs_write = {yr: existing_map[yr] is None for yr in years}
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
            ex = existing_map[yr]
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

    if isinstance(written, dict):
        meta_now = OR_BUILD_UNIT_META.get() or {}
        decl_for_var = (meta_now.get("declared_units") or {}).get(
            holder.variable.name, set()
        )
        pub_name = OR_REPORTED_TO_PUBLIC.get(holder.variable.name)
        pub_h = (
            sim.get_holder(pub_name)
            if sim is not None and pub_name is not None
            else None
        )
        for yr in years:
            prior_rows = written.get((id(holder), eff_branch, str(yr))) or set()
            keep_rows = prior_rows | yr_written_rows[yr]
            has_pub_yr = (
                pub_h is not None
                and get_stored_input(pub_h, yr, eff_branch) is not None
            )
            for i in range(count):
                if (
                    i not in keep_rows
                    and (has_pub_yr or i in decl_for_var)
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
    is_whole_year_months = (
        p_obj.unit == MONTH and p_obj.size >= 12 and p_obj.size % 12 == 0
    )
    if not years or (len(years) <= 1 and not is_whole_year_months):
        return False

    sim = getattr(holder, "simulation", None)
    eff_branch = get_input_branch(holder) if branch_name == "default" else branch_name
    visible_bns = _visible_branch_names(sim, eff_branch)
    pub_inputs = {}
    rep_inputs = {}
    has_companion_only = False
    has_any_known = False
    for yr in years:
        pub_in = None
        rep_in = None
        for bn_v in visible_bns:
            if pub_in is None:
                pub_in = get_stored_input(holder, yr, bn_v)
            if rep_in is None and rep_holder is not None:
                rep_in = get_stored_input(rep_holder, yr, bn_v)
            if pub_in is not None and (rep_holder is None or rep_in is not None):
                break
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


def snapshot_or_build_simulation(simulation):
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
                ds_family = set(getattr(ds, "_family_files", ()))
                ds_own_arrays = {}
                for fn_o in ds_own:
                    if "_" in fn_o:
                        bn_o, p_str_o = fn_o.rsplit("_", 1)
                        try:
                            arr_o = ds.get(as_period(p_str_o), branch_name=bn_o)
                            if arr_o is not None:
                                ds_own_arrays[fn_o] = (
                                    bn_o,
                                    p_str_o,
                                    arr_o.copy() if hasattr(arr_o, "copy") else arr_o,
                                )
                        except Exception:
                            pass
                ds_has_inputs = "_inputs" in ds.__dict__
                ds_inputs = set(ds.__dict__["_inputs"]) if ds_has_inputs else None
                ds_snap = (
                    ds_files,
                    ds_enums,
                    ds_derived,
                    ds_seqs,
                    ds_own,
                    ds_family,
                    ds_own_arrays,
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
    has_si = "start_instant" in simulation.__dict__
    prev_si = simulation.__dict__.get("start_instant")
    has_mcr = "macro_cache_read" in simulation.__dict__
    prev_mcr = simulation.__dict__.get("macro_cache_read")
    has_iv = "input_variables" in simulation.__dict__
    raw_iv = simulation.__dict__.get("input_variables")
    prev_iv = list(raw_iv) if isinstance(raw_iv, list) else raw_iv
    has_ifd = "_inputs_from_dataset" in simulation.__dict__
    prev_ifd = simulation.__dict__.get("_inputs_from_dataset")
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
        has_si,
        prev_si,
        has_mcr,
        prev_mcr,
        has_iv,
        prev_iv,
        has_ifd,
        prev_ifd,
    )


def restore_or_build_simulation(simulation, snapshot):
    """Restore ``simulation`` to the exact state captured before a failed build."""
    if simulation is None or snapshot is None:
        return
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
        has_si,
        prev_si,
        has_mcr,
        prev_mcr,
        has_iv,
        prev_iv,
        has_ifd,
        prev_ifd,
    ) = snapshot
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
                (
                    arr_snap,
                    seqs_snap,
                    has_inputs,
                    inputs_snap,
                    has_shared,
                    shared_snap,
                ) = ms_snap
                ms._arrays.clear()
                for k, (orig_v, saved_v, was_w, _is_shared_k) in arr_snap.items():
                    if isinstance(orig_v, np.ndarray) and isinstance(
                        saved_v, np.ndarray
                    ):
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
                if hasattr(ms, "_sequence_numbers"):
                    ms._sequence_numbers = dict(seqs_snap)
                if has_inputs:
                    ms.__dict__["_inputs"] = set(inputs_snap)
                else:
                    ms.__dict__.pop("_inputs", None)
                if has_shared:
                    ms.__dict__["_shared"] = set(shared_snap)
                else:
                    ms.__dict__.pop("_shared", None)
            ds = getattr(sh, "_disk_storage", None)
            if ds is not None:
                if ds_snap is None:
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
                        ds_family,
                        ds_own_arrays,
                        ds_has_inputs,
                        ds_inputs,
                    ) = ds_snap
                    import os as _os_ds

                    cur_family = set(getattr(ds, "_family_files", ())) | set(
                        getattr(ds, "_files", {}).values()
                    )
                    for new_path in cur_family - ds_family:
                        try:
                            _os_ds.unlink(new_path)
                        except OSError:
                            pass
                    ds._files = dict(ds_files)
                    ds._enums = dict(ds_enums)
                    ds._derived = set(ds_derived)
                    ds._sequence_numbers = dict(ds_seqs)
                    ds._own_paths = dict(ds_own)
                    if hasattr(ds, "_family_files"):
                        ds._family_files.clear()
                        ds._family_files.update(ds_family)
                    for fn_o, (bn_o, p_str_o, arr_o) in ds_own_arrays.items():
                        path_o = ds_own.get(fn_o)
                        if path_o is not None:
                            try:
                                raw_save = (
                                    arr_o.view(np.ndarray)
                                    if hasattr(arr_o, "possible_values")
                                    else arr_o
                                )
                                np.save(path_o, raw_save)
                            except Exception:
                                pass
                    if ds_has_inputs:
                        ds.__dict__["_inputs"] = set(ds_inputs)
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
    if has_si:
        simulation.__dict__["start_instant"] = prev_si
    else:
        simulation.__dict__.pop("start_instant", None)
    if has_mcr:
        simulation.__dict__["macro_cache_read"] = prev_mcr
    else:
        simulation.__dict__.pop("macro_cache_read", None)
    if has_iv:
        simulation.__dict__["input_variables"] = (
            list(prev_iv) if isinstance(prev_iv, list) else prev_iv
        )
    else:
        simulation.__dict__.pop("input_variables", None)
    if has_ifd:
        simulation.__dict__["_inputs_from_dataset"] = prev_ifd
    else:
        simulation.__dict__.pop("_inputs_from_dataset", None)


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
    return None
