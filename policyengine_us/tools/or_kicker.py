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
OR_MISSING_REPORTED_SENTINEL = -1e30
OR_MISSING_REPORTED_THRESHOLD = -1e20
OR_REPORTED_INPUT_COMPANIONS = {
    OR_TAX_BEFORE_CREDITS: REPORTED_OR_TAX_BEFORE_CREDITS,
    OR_PRIOR_YEAR_TAX: REPORTED_OR_PRIOR_YEAR_TAX,
}
OR_REPORTED_TO_PUBLIC = {rep: pub for pub, rep in OR_REPORTED_INPUT_COMPANIONS.items()}
OR_KICKER_CANONICAL_VARIABLES = (
    (OR_TAX_BEFORE_CREDITS, REPORTED_OR_TAX_BEFORE_CREDITS),
    (OR_PRIOR_YEAR_TAX, REPORTED_OR_PRIOR_YEAR_TAX),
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


def record_or_build_unit_meta(situation, default_period, meta, *, merge_only=False):
    """Record per-unit period declaration order and float32 provenance."""
    if meta is None or not isinstance(situation, dict):
        return
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict) or not tax_units:
        return

    unit_order = meta.setdefault("unit_order", {})
    unit_f32 = meta.setdefault("unit_f32", {})
    unit_supplied = meta.setdefault("unit_supplied", {})
    n_u = len(tax_units)
    meta["n_units"] = n_u
    tracked_vars = (
        set(OR_REPORTED_INPUT_COMPANIONS)
        | set(OR_REPORTED_INPUT_COMPANIONS.values())
        | {OR_OTHER_STATE_CREDIT}
    )

    def _mark_supplied(tname, bk, u_idx):
        prev = unit_supplied.get((tname, bk))
        if prev is not None and prev[0] == n_u:
            prev[1].add(u_idx)
        else:
            unit_supplied[(tname, bk)] = (n_u, {u_idx})

    for unit_idx, tax_unit in enumerate(tax_units.values()):
        if not isinstance(tax_unit, dict):
            continue
        for var_name in tracked_vars:
            if var_name not in tax_unit:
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
                ord_map = unit_order.setdefault((tname, unit_idx), {})
                if not merge_only:
                    ord_map.clear()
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
                    if bk not in ord_map:
                        ord_map[bk] = max(ord_map.values(), default=-1) + 1
                    unit_f32[(tname, bk, unit_idx)] = _is_float32_input(v)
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
                for tname in target_names:
                    ord_map = unit_order.setdefault((tname, idx_key), {})
                    if bk not in ord_map:
                        ord_map[bk] = max(ord_map.values(), default=-1) + 1
                    # Core's expand_axes uses np.linspace (float64).
                    unit_f32[(tname, bk, idx_key)] = False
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
            if kept:
                tax_unit[public_var] = kept
            else:
                del tax_unit[public_var]
            existing_rep = tax_unit.get(reported_var)
            if isinstance(existing_rep, dict):
                for k, v in moved.items():
                    existing_rep.setdefault(k, v)
            elif existing_rep is None:
                tax_unit[reported_var] = moved
        elif raw_reports is not None:
            if (
                default_period is not None
                and oregon_kicker_target_years(default_period) is not None
            ):
                del tax_unit[public_var]
                existing_rep = tax_unit.get(reported_var)
                if isinstance(existing_rep, dict):
                    existing_rep.setdefault(default_period, raw_reports)
                elif existing_rep is None:
                    tax_unit[reported_var] = {default_period: raw_reports}

    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        new_axes = []
        for group in axes:
            if not isinstance(group, (list, tuple)):
                new_axes.append(group)
                continue
            new_group = []
            for axis in group:
                if (
                    isinstance(axis, dict)
                    and axis.get("name") == public_var
                    and oregon_kicker_target_years(
                        default_period
                        if axis.get("period") is None
                        else axis.get("period")
                    )
                    is not None
                ):
                    ax_copy = dict(axis)
                    ax_copy["name"] = reported_var
                    new_group.append(ax_copy)
                else:
                    new_group.append(axis)
            new_axes.append(new_group)
        situation["axes"] = new_axes


def move_sparse_oregon_tax_inputs(situation, default_period, tax_benefit_system=None):
    """Keep the supplied entries of sparse annual Oregon kicker tax inputs."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict):
        return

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
):
    """Resolve a SimulationBuilder input_buffer dict for an OR kicker variable
    into per-year arrays matching Core's key_period_size execution order,
    tiling unequal-length arrays and honoring per-unit period order,
    supplied-row provenance, and float32 provenance."""
    raw_entries = []
    target_count = 0
    for buf_idx, (bk, arr) in enumerate(sub_buf.items()):
        ys = oregon_kicker_target_years(bk)
        if not ys:
            continue
        bp = as_period(bk)
        raw_arr = np.asarray(arr)
        if raw_arr.ndim == 0:
            raw_arr = raw_arr.reshape(1)
        if len(raw_arr) > target_count:
            target_count = len(raw_arr)
        raw_entries.append((key_period_size(bp), buf_idx, bk, bp, ys, raw_arr))

    if not raw_entries or target_count == 0:
        return {}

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
    eff_n_units = n_units if (n_units and n_units > 0) else target_count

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
            unit_i = i % eff_n_units
            u_ord = (
                unit_order.get((var_name, unit_i), {})
                if (unit_order is not None and var_name is not None)
                else {}
            )
            if len(group) > 1 and u_ord:
                ordered_group = sorted(
                    group,
                    key=lambda item: (
                        u_ord.get(item[2], len(group) + item[1]),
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
                is_f32_i = arr_f32 or (
                    bool(unit_f32.get((var_name, bk, unit_i), False))
                    if (unit_f32 is not None and var_name is not None)
                    else False
                )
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


def _read_existing_or_companion_input(holder, yr, eff_branch, count):
    """Read an existing stored input for ``yr`` from ``holder`` (or its public
    counterpart if ``holder`` has none) when its length matches ``count``."""
    from policyengine_core.holders.helpers import get_stored_input

    ex = get_stored_input(holder, yr, eff_branch)
    if ex is not None and len(ex) == count:
        return ex
    sim = getattr(holder, "simulation", None)
    pub_name = OR_REPORTED_TO_PUBLIC.get(getattr(holder.variable, "name", None))
    if (
        sim is not None
        and pub_name is not None
        and pub_name in sim.tax_benefit_system.variables
    ):
        pub_h = sim.get_holder(pub_name)
        if pub_h is not None:
            pub_ex = get_stored_input(pub_h, yr, eff_branch)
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
    eff_n_units = n_units if (n_units and n_units > 0) else count

    for i in range(count):
        unit_i = i % eff_n_units
        u_ord = unit_order.get((v_name, unit_i), {}) if unit_order is not None else {}
        ordered = sorted(
            prepared,
            key=lambda item: (u_ord.get(item[2], len(prepared) + item[0]), item[0]),
        )
        for _bi, p_obj, bk, years, total, arr_is_f32, raw_array in ordered:
            total_i = float(total[i])
            if total_i <= OR_MISSING_REPORTED_THRESHOLD:
                continue
            is_f32_i = arr_is_f32 or (
                bool(unit_f32.get((v_name, bk, unit_i), False))
                if unit_f32 is not None
                else False
            )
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

    written_yrs = []
    for yr in all_years:
        if yr_needs_write[yr]:
            orig_h_set_input(holder, yr, per_yr_arrs[yr], branch_name=branch_name)
            written_yrs.append(yr)
            if written is not None:
                written.add((id(holder), eff_branch, str(yr)))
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
        if written is None:
            return False
        if w_key not in written:
            written.add(w_key)
            return False
        existing = get_stored_input(holder, p_obj, eff_branch)
        if existing is None:
            return False
        refuse_on_read_only(sim, "set_input")
        evaluated = _eval_numeric_input(array)
        parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
        incoming = holder._to_array(parsed_arr, validate_nan=True)
        _check_one_value_each(holder, incoming)
        merged = np.where(
            incoming > OR_MISSING_REPORTED_THRESHOLD, incoming, existing
        ).astype(holder.variable.dtype)
        orig_h_set_input(holder, p_obj, merged, branch_name=branch_name)
        return True

    if p_obj.unit == YEAR:
        return False

    years = oregon_kicker_target_years(p_obj)
    if not years:
        return False

    refuse_on_read_only(sim, "set_input")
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

    for i in range(count):
        total_i = float(total[i])
        if total_i <= OR_MISSING_REPORTED_THRESHOLD:
            continue
        is_f32_i = is_f32 or (
            f32_mask is not None and i < len(f32_mask) and bool(f32_mask[i])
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

    for yr in years:
        if yr_needs_write[yr]:
            orig_h_set_input(holder, yr, per_yr_arrs[yr], branch_name=branch_name)
            if written is not None:
                written.add((id(holder), eff_branch, str(yr)))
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
    if not years:
        return False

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

    sim = getattr(holder, "simulation", None)
    refuse_on_read_only(sim, "set_input")
    evaluated = _eval_numeric_input(array)
    parsed_arr = parse_boolean_input(holder.variable, p_obj, evaluated)
    total = holder._to_array(parsed_arr, validate_nan=True, divide=True)
    _check_one_value_each(holder, total)

    is_f32 = getattr(total, "dtype", None) == np.float32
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
        if missing_yrs:
            if known_vals and _matches_core_float_total(
                total_i, known_vals, is_float32=is_f32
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
            if not _matches_core_float_total(total_i, known_vals, is_float32=is_f32):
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
    return True


def _lookup_credit_supplied_mask(holder, yr, eff_branch):
    """Look up the supplied-row boolean mask for OR_OTHER_STATE_CREDIT."""
    yr_key = str(yr)
    mask_map = getattr(holder, "_or_credit_supplied_mask", None)
    sim = getattr(holder, "simulation", None)
    bns = (
        sim._get_visible_branch_names()
        if sim is not None and eff_branch == getattr(sim, "branch_name", "default")
        else (eff_branch,)
    )
    if isinstance(mask_map, dict):
        for bn in bns:
            mask = mask_map.get((bn, yr_key))
            if mask is not None:
                return mask
    return None


def finalize_or_other_state_credit(
    holder,
    buf,
    population_count,
    orig_h_set_input,
    *,
    unit_order=None,
    unit_f32=None,
    unit_supplied=None,
    n_units=None,
):
    """Finalize buffered or_credit_for_taxes_paid_to_another_state inputs while
    preserving omitted tax units across mixed YEAR / non-YEAR selectors."""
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
    from policyengine_core.simulations.simulation_builder import _buffer_period

    var = holder.variable
    if getattr(var, "is_neutralized", False):
        return
    sim = getattr(holder, "simulation", None)
    v_name = var.name
    eff_branch = get_input_branch(holder)
    eff_n_units = n_units if (n_units and n_units > 0) else population_count

    in_ps = [_buffer_period(k) for k in buf]
    sorted_ps = sorted(in_ps, key=key_period_size)
    groups = []
    for pv in sorted_ps:
        if var.end is not None and pv.start.date > var.end:
            continue
        sz = key_period_size(pv)
        if groups and groups[-1][0] == sz:
            groups[-1][1].append(pv)
        else:
            groups.append((sz, [pv]))

    per_yr = {}
    touched_yrs = []
    seen_yrs = set()
    non_year_ps = []

    def _ensure_year(yr):
        if yr not in per_yr:
            ex = get_stored_input(holder, yr, eff_branch)
            if ex is not None and len(ex) == population_count:
                arr_ex = np.array(ex, dtype=np.float32, copy=True)
                sup_mask = _lookup_credit_supplied_mask(holder, yr, eff_branch)
                if sup_mask is not None and len(sup_mask) == population_count:
                    arr_ex = np.where(
                        sup_mask,
                        arr_ex,
                        np.float32(OR_MISSING_REPORTED_SENTINEL),
                    )
                per_yr[yr] = arr_ex
            else:
                per_yr[yr] = np.full(
                    population_count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32
                )
        if yr not in seen_yrs:
            seen_yrs.add(yr)
            touched_yrs.append(yr)

    def _sup_info_for(bk):
        if not isinstance(unit_supplied, dict):
            return None
        return unit_supplied.get((v_name, bk))

    for _sz, grp_ps in groups:
        prepared = []
        for buf_idx, pv in enumerate(grp_ps):
            bk = str(pv)
            vals = buf[bk]
            arr = np.tile(vals, population_count // len(vals))
            years = oregon_kicker_target_years(pv)
            if not years:
                holder.set_input(pv, arr)
                continue
            refuse_on_read_only(sim, "set_input")
            evaluated = _eval_numeric_input(arr)
            parsed = parse_boolean_input(var, pv, evaluated)
            if pv.unit == YEAR:
                total = holder._to_array(parsed, validate_nan=True)
            else:
                total = holder._to_array(parsed, validate_nan=True, divide=True)
                non_year_ps.append(pv)
            _check_one_value_each(holder, total)
            arr_is_f32 = getattr(total, "dtype", None) == np.float32
            sup_info = _sup_info_for(bk)
            prepared.append((buf_idx, pv, bk, years, total, arr_is_f32, arr, sup_info))
            for yr in years:
                _ensure_year(yr)

        if not prepared:
            continue

        for i in range(population_count):
            unit_i = i % eff_n_units
            u_ord = (
                unit_order.get((v_name, unit_i), {}) if unit_order is not None else {}
            )
            if len(prepared) > 1 and u_ord:
                ordered = sorted(
                    prepared,
                    key=lambda item: (
                        u_ord.get(item[2], len(prepared) + item[0]),
                        item[0],
                    ),
                )
            else:
                ordered = prepared

            for _bi, pv, bk, years, total, arr_is_f32, raw_arr, sup_info in ordered:
                if sup_info is not None:
                    rec_n, sup_idxs = sup_info
                    if rec_n > 0 and (i % rec_n) not in sup_idxs:
                        continue
                val_i = float(total[i])
                if pv.unit == YEAR:
                    per_yr[years[0]][i] = np.float32(val_i)
                    continue
                is_f32_i = arr_is_f32 or (
                    bool(unit_f32.get((v_name, bk, unit_i), False))
                    if unit_f32 is not None
                    else False
                )
                known_vals = []
                missing_yrs = []
                for yr in years:
                    cur_v = float(per_yr[yr][i])
                    if cur_v > OR_MISSING_REPORTED_THRESHOLD:
                        known_vals.append(float(np.float32(cur_v)))
                    else:
                        missing_yrs.append(yr)
                if missing_yrs:
                    if known_vals and _matches_core_float_total(
                        val_i, known_vals, is_float32=is_f32_i
                    ):
                        share_i = np.float32(0.0)
                    else:
                        share_i = np.float32(
                            (val_i - sum(known_vals)) / len(missing_yrs)
                        )
                    for yr in missing_yrs:
                        per_yr[yr][i] = share_i
                else:
                    if not _matches_core_float_total(
                        val_i, known_vals, is_float32=is_f32_i
                    ):
                        message = (
                            f"Inconsistent input for {v_name} at {pv}: "
                            f"{raw_arr} != {sum(known_vals)}."
                        )
                        raise PeriodMismatchError(
                            v_name,
                            pv,
                            var.definition_period,
                            message,
                            input_index=i,
                        )

    prev_masks = getattr(holder, "_or_credit_supplied_mask", None)
    new_masks = dict(prev_masks) if isinstance(prev_masks, dict) else {}
    for yr in touched_yrs:
        sup_arr = per_yr[yr] > OR_MISSING_REPORTED_THRESHOLD
        clean_arr = np.where(
            sup_arr,
            per_yr[yr],
            np.float32(0.0),
        ).astype(var.dtype)
        orig_h_set_input(holder, yr, clean_arr, branch_name="default")
        new_masks[(eff_branch, str(yr))] = sup_arr.copy()
    if touched_yrs:
        holder._or_credit_supplied_mask = new_masks
    for pv in non_year_ps:
        try:
            selected = _selected_input_period(var, pv)
            _drop_calculated_over_own_period(holder, selected, eff_branch)
        except Exception:
            pass


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
    return None
