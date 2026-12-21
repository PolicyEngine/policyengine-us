from collections import defaultdict
from contextvars import ContextVar
from decimal import Decimal
import math
import numbers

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
OR_KICKER_CANONICAL_VARIABLES = (
    (OR_TAX_BEFORE_CREDITS, REPORTED_OR_TAX_BEFORE_CREDITS),
    (OR_PRIOR_YEAR_TAX, REPORTED_OR_PRIOR_YEAR_TAX),
    (OR_OTHER_STATE_CREDIT, None),
)
OR_BUILD_WRITTEN_YEARS = ContextVar("OR_BUILD_WRITTEN_YEARS", default=None)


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
    """Evaluate string/bytes arithmetic expressions matching Core's parser."""
    if isinstance(value, (bytes, bytearray)):
        try:
            text = value.decode("utf-8")
        except Exception:
            return value
        return eval_expression(text)
    if isinstance(value, str):
        return eval_expression(value)
    if isinstance(value, (list, tuple)):
        if any(isinstance(item, (str, bytes, bytearray)) for item in value):
            return [_eval_numeric_input(item) for item in value]
    return value


def _as_numeric_amount(amount):
    if isinstance(amount, np.ndarray):
        if amount.ndim != 0:
            return None
        amount = amount.item()
    if isinstance(amount, (bool, np.bool_)):
        return float(amount)
    if isinstance(amount, (numbers.Real, Decimal, np.number)):
        val = float(amount)
        return val if math.isfinite(val) else None
    if isinstance(amount, (bytes, bytearray)):
        try:
            amount = amount.decode("utf-8")
        except Exception:
            return None
    if isinstance(amount, str):
        try:
            evaluated = eval_expression(amount)
        except Exception:
            return None
        if isinstance(evaluated, np.ndarray):
            if evaluated.ndim != 0:
                return None
            evaluated = evaluated.item()
        if isinstance(evaluated, (bool, np.bool_)):
            return float(evaluated)
        if isinstance(evaluated, (numbers.Real, Decimal, np.number)):
            val = float(evaluated)
            return val if math.isfinite(val) else None
    return None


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


def _deduplicate_reports(reports):
    """Match Core's input_buffer deduplication by canonical period string."""
    dedup = {}
    alias_keys = defaultdict(list)
    invalid_years = set()
    for key, amount in reports.items():
        if amount is None:
            continue
        years = oregon_kicker_target_years(key)
        if years is None:
            continue
        if _as_numeric_amount(amount) is None:
            # Never drop an invalid alias key before Core validates it.
            invalid_years.update(years)
        orig_period = as_period(key)
        buf_key = str(orig_period)
        buf_period = as_period(buf_key)
        alias_keys[buf_key].append(key)
        dedup[buf_key] = (buf_period, buf_key, years, amount)
    return list(dedup.values()), alias_keys, invalid_years


def _resolve_unit_reports(reports):
    """Resolve one tax unit's period map using Core's key_period_size order."""
    parsed, alias_keys, invalid_years = _deduplicate_reports(reports)
    # Python's Timsort is stable, matching Core's finalize_variables_init order.
    parsed.sort(key=lambda item: key_period_size(item[0]))

    resolved = {}
    resolved_order_key = {}
    resolved_buf_keys = {}
    buf_key_years = {}
    non_canonical_years = set()
    conflicted_years = set(invalid_years)

    for buf_period, buf_key, years, amount in parsed:
        order_key = key_period_size(buf_period)
        if buf_period.unit == YEAR:
            # Same-unit YEAR inputs call Holder._set directly and overwrite
            # any value already written by a shorter-unit period.
            yr = years[0]
            resolved[yr] = amount
            resolved_order_key[yr] = order_key
            resolved_buf_keys[yr] = buf_key
            buf_key_years[buf_key] = [yr]
            if any(str(orig_k) != str(yr) for orig_k in alias_keys[buf_key]):
                non_canonical_years.add(yr)
            continue

        num_amount = _as_numeric_amount(amount)
        if num_amount is None:
            conflicted_years.update(years)
            continue

        known_vals = []
        missing_years = []
        can_eval = True
        for yr in years:
            if yr in resolved:
                known_val = _as_numeric_amount(resolved[yr])
                if known_val is None:
                    can_eval = False
                    break
                known_vals.append(known_val)
            else:
                missing_years.append(yr)

        if not can_eval:
            conflicted_years.update(years)
            continue

        is_f32 = _is_float32_input(amount)
        if missing_years:
            if known_vals and _matches_core_float_total(
                num_amount, known_vals, is_float32=is_f32
            ):
                share = 0.0
            else:
                known_sum = sum(float(np.float32(v)) for v in known_vals)
                share = (num_amount - known_sum) / len(missing_years)
            for yr in missing_years:
                resolved[yr] = share
                resolved_order_key[yr] = order_key
                resolved_buf_keys[yr] = buf_key
            buf_key_years[buf_key] = list(years)
            if len(years) > 1 or any(
                str(orig_k) != str(years[0]) for orig_k in alias_keys[buf_key]
            ):
                non_canonical_years.update(years)
        else:
            if _matches_core_float_total(num_amount, known_vals, is_float32=is_f32):
                buf_key_years[buf_key] = list(years)
                non_canonical_years.update(years)
            else:
                # Inconsistent non-YEAR input: leave conflicting keys intact
                # so Core raises PeriodMismatchError identically.
                conflicted_years.update(years)

    if conflicted_years:
        changed = True
        while changed:
            changed = False
            for bk, yrs in list(buf_key_years.items()):
                if any(yr in conflicted_years for yr in yrs):
                    before = len(conflicted_years)
                    conflicted_years.update(yrs)
                    del buf_key_years[bk]
                    if len(conflicted_years) > before:
                        changed = True
        for yr in conflicted_years:
            resolved.pop(yr, None)
            resolved_order_key.pop(yr, None)
            resolved_buf_keys.pop(yr, None)
            non_canonical_years.discard(yr)

    year_to_keys = defaultdict(set)
    for bk, yrs in buf_key_years.items():
        for yr in yrs:
            year_to_keys[yr].update(alias_keys[bk])

    return (
        resolved,
        resolved_order_key,
        resolved_buf_keys,
        year_to_keys,
        non_canonical_years,
    )


def _rewrite_axes_for_variable(
    situation,
    default_period,
    public_var,
    reported_var,
    unit_resolved_by_index,
):
    axes = situation.get("axes")
    if not isinstance(axes, (list, tuple)):
        return set(), defaultdict(set)
    target_var = reported_var if reported_var is not None else public_var
    axis_periods = set()
    preserve_raw_by_unit = defaultdict(set)

    new_axes = list(axes)
    axes_changed = False
    for group_idx, group in enumerate(axes):
        if not isinstance(group, (list, tuple)):
            continue
        other_axes = []
        matching_by_unit = defaultdict(list)
        unit_order = []
        changed = False
        first_matching_axis = None
        for axis in group:
            if not isinstance(axis, dict) or axis.get("name") != public_var:
                other_axes.append(axis)
                continue
            raw_period = axis.get("period")
            eff_period = default_period if raw_period is None else raw_period
            years = oregon_kicker_target_years(eff_period)
            if years is None:
                other_axes.append(axis)
                continue
            changed = True
            if first_matching_axis is None:
                first_matching_axis = axis
            axis_periods.update(years)
            idx = axis.get("index", 0)
            idx_key = int(idx) if isinstance(idx, (int, np.integer)) else idx
            if idx_key not in matching_by_unit:
                unit_order.append(idx_key)
            matching_by_unit[idx_key].append((axis, eff_period, years))

        if not changed:
            continue

        new_group = list(other_axes)
        fallback_constant_axis = None

        for idx_key in unit_order:
            unit_axes = matching_by_unit[idx_key]
            unit_res, unit_ord, unit_bks = unit_resolved_by_index.get(
                idx_key, ({}, {}, {})
            )
            numeric_axes = []
            for axis, eff_period, years in unit_axes:
                count = axis.get("count")
                raw_min = axis.get("min")
                raw_max = axis.get("max", raw_min) if count == 1 else axis.get("max")
                min_val = _as_numeric_amount(raw_min)
                max_val = _as_numeric_amount(raw_max)
                if min_val is None or max_val is None:
                    ax_copy = dict(axis)
                    ax_copy["name"] = target_var
                    new_group.append(ax_copy)
                    continue
                ax_period = as_period(str(as_period(eff_period)))
                ax_order = key_period_size(ax_period)
                numeric_axes.append(
                    (
                        ax_order,
                        ax_period,
                        str(ax_period),
                        years,
                        min_val,
                        max_val,
                        axis,
                        _is_float32_input(raw_min) and _is_float32_input(raw_max),
                    )
                )

            if not numeric_axes:
                continue

            axis_buf_keys = {item[2] for item in numeric_axes}
            events = []
            for yr, raw_v in unit_res.items():
                val = _as_numeric_amount(raw_v)
                if val is None:
                    continue
                # If an axis targets the exact same canonical period string as
                # a static report, Core overwrites that slot in input_buffer.
                if unit_bks.get(yr) in axis_buf_keys:
                    continue
                ord_k = unit_ord[yr]
                events.append((ord_k, 0, "static", yr, val, val, None, False))

            for (
                ax_order,
                ax_period,
                _bk,
                years,
                min_val,
                max_val,
                axis,
                is_f32,
            ) in numeric_axes:
                events.append(
                    (
                        ax_order,
                        1,
                        "axis",
                        (ax_period, years),
                        min_val,
                        max_val,
                        axis,
                        is_f32,
                    )
                )

            events.sort(key=lambda item: (item[0], item[1]))

            # Replay static inputs and parallel axes in Core's exact order.
            # state[yr] = (v_min, v_max, is_axis_driven, template_axis)
            state = {}
            raw_conflict_axes = []
            for _ord, _rank, kind, payload, v_min, v_max, axis, is_f32 in events:
                if kind == "static":
                    yr = payload
                    state[yr] = (v_min, v_max, False, None)
                    continue
                ax_period, years = payload
                if ax_period.unit == YEAR:
                    state[years[0]] = (v_min, v_max, True, axis)
                    continue
                known_yrs = [yr for yr in years if yr in state]
                missing_yrs = [yr for yr in years if yr not in state]
                if missing_yrs:
                    pre_min = sum(state[yr][0] for yr in known_yrs)
                    pre_max = sum(state[yr][1] for yr in known_yrs)
                    n_div = len(missing_yrs)
                    if known_yrs and _matches_core_float_total(
                        v_min,
                        [state[yr][0] for yr in known_yrs],
                        is_float32=is_f32,
                    ):
                        s_min = 0.0
                    else:
                        s_min = (v_min - pre_min) / n_div
                    if known_yrs and _matches_core_float_total(
                        v_max,
                        [state[yr][1] for yr in known_yrs],
                        is_float32=is_f32,
                    ):
                        s_max = 0.0
                    else:
                        s_max = (v_max - pre_max) / n_div
                    for yr in missing_yrs:
                        state[yr] = (s_min, s_max, True, axis)
                else:
                    all_static = all(not state[yr][2] for yr in years)
                    if (
                        all_static
                        and v_min == v_max
                        and _matches_core_float_total(
                            v_min,
                            [state[yr][0] for yr in years],
                            is_float32=is_f32,
                        )
                    ):
                        continue
                    # All target years were already populated before this
                    # non-YEAR axis: keep the axis and those pre-axis reports
                    # un-canonicalized on target_var so Core validates them.
                    preserve_raw_by_unit[idx_key].update(years)
                    ax_copy = dict(axis)
                    ax_copy["name"] = target_var
                    raw_conflict_axes.append(ax_copy)

            preserved_yrs = preserve_raw_by_unit.get(idx_key, set())
            for yr, (v_min, v_max, is_axis_driven, tmpl_axis) in state.items():
                if yr in preserved_yrs:
                    continue
                if is_axis_driven and tmpl_axis is not None:
                    ax_yr = dict(tmpl_axis)
                    ax_yr["name"] = target_var
                    ax_yr["period"] = str(yr)
                    ax_yr["min"] = v_min
                    if "max" in ax_yr or ax_yr.get("count") != 1:
                        ax_yr["max"] = v_max
                    new_group.append(ax_yr)
                elif fallback_constant_axis is None and yr in axis_periods:
                    tmpl = numeric_axes[0][6]
                    ax_const = dict(tmpl)
                    ax_const["name"] = target_var
                    ax_const["period"] = str(yr)
                    ax_const["min"] = v_min
                    if "max" in ax_const or ax_const.get("count") != 1:
                        ax_const["max"] = v_max
                    fallback_constant_axis = ax_const
            new_group.extend(raw_conflict_axes)

        if not new_group:
            if fallback_constant_axis is not None:
                new_group.append(fallback_constant_axis)
            elif first_matching_axis is not None:
                ax_copy = dict(first_matching_axis)
                ax_copy["name"] = target_var
                new_group.append(ax_copy)

        new_axes[group_idx] = new_group
        axes_changed = True
    if axes_changed:
        situation["axes"] = new_axes
    return axis_periods, preserve_raw_by_unit


def _move_sparse_variable(
    situation, tax_units, default_period, public_var, reported_var
):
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
    if not has_axis and not any(
        isinstance(tax_unit, dict) and public_var in tax_unit
        for tax_unit in tax_units.values()
    ):
        return

    if reported_var is not None and len(tax_units) >= 2:
        # Check whether all tax units supply identical canonical YEAR-only keys
        # with no axes (dense); otherwise move raw inputs and axes verbatim to
        # the sentinel-backed companion variable so Core's own SimulationBuilder
        # executes every axis group, duplicate check, expression, dtype, and
        # key_period_size division identically to a single-unit simulation while
        # preserving OR_MISSING_REPORTED_SENTINEL for omitted units.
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

        if not is_fully_dense_annual:
            for tax_unit in tax_units.values():
                if not isinstance(tax_unit, dict) or public_var not in tax_unit:
                    continue
                raw_reports = tax_unit.pop(public_var)
                if isinstance(raw_reports, dict):
                    existing_rep = tax_unit.get(reported_var)
                    if isinstance(existing_rep, dict):
                        for k, v in raw_reports.items():
                            existing_rep.setdefault(k, v)
                    elif existing_rep is None:
                        tax_unit[reported_var] = raw_reports
                elif raw_reports is not None:
                    if default_period is not None:
                        existing_rep = tax_unit.get(reported_var)
                        if isinstance(existing_rep, dict):
                            existing_rep.setdefault(default_period, raw_reports)
                        elif existing_rep is None:
                            tax_unit[reported_var] = {default_period: raw_reports}
                    elif reported_var not in tax_unit:
                        tax_unit[reported_var] = raw_reports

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
            return

    reports_by_period = defaultdict(list)
    unit_entries = {}
    unit_resolved_by_index = {}
    unit_index_by_id = {}
    for unit_idx, tax_unit in enumerate(tax_units.values()):
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        raw_reports = tax_unit[public_var]
        if isinstance(raw_reports, dict):
            reports = raw_reports.copy()
        elif default_period is not None:
            reports = {default_period: raw_reports}
        else:
            continue

        (
            resolved,
            resolved_ord,
            resolved_bks,
            year_to_keys,
            non_canonical_years,
        ) = _resolve_unit_reports(reports)
        if resolved:
            unit_resolved_by_index[unit_idx] = (
                resolved,
                resolved_ord,
                resolved_bks,
            )
            uid = id(tax_unit)
            unit_index_by_id[uid] = unit_idx
            unit_entries[uid] = (
                tax_unit,
                reports,
                year_to_keys,
                non_canonical_years,
            )
            for yr, amount in resolved.items():
                reports_by_period[yr].append(
                    (tax_unit, amount, yr in non_canonical_years)
                )

    if len(tax_units) >= 2:
        axis_periods, preserve_raw_by_unit = _rewrite_axes_for_variable(
            situation,
            default_period,
            public_var,
            reported_var,
            unit_resolved_by_index,
        )
    else:
        axis_periods, preserve_raw_by_unit = set(), defaultdict(set)

    modified_units = set()
    for period, reports in reports_by_period.items():
        reporting_units = {id(tax_unit) for tax_unit, _, _ in reports}
        period_str = str(period)
        is_sparse = (
            reported_var is not None
            and len(tax_units) >= 2
            and (len(reporting_units) < len(tax_units) or period in axis_periods)
        )
        needs_canonicalize = any(non_canon for _, _, non_canon in reports)
        if not is_sparse and not needs_canonicalize:
            continue
        for tax_unit, amount, _ in reports:
            uid = id(tax_unit)
            unit_idx = unit_index_by_id[uid]
            _, tax_inputs, year_to_keys, _ = unit_entries[uid]
            preserved_yrs = preserve_raw_by_unit.get(unit_idx, ())
            if period in preserved_yrs:
                if is_sparse:
                    for old_key in year_to_keys.get(period, ()):
                        if old_key in tax_inputs:
                            orig_val = tax_inputs.pop(old_key)
                            tax_unit.setdefault(reported_var, {})[old_key] = orig_val
                    modified_units.add(uid)
                continue
            for old_key in year_to_keys.get(period, ()):
                tax_inputs.pop(old_key, None)
            if is_sparse:
                tax_unit.setdefault(reported_var, {})[period_str] = amount
            else:
                tax_inputs[period_str] = amount
            modified_units.add(uid)

    for uid in modified_units:
        tax_unit, tax_inputs, _, _ = unit_entries[uid]
        if tax_inputs:
            tax_unit[public_var] = tax_inputs
        else:
            del tax_unit[public_var]


def move_sparse_oregon_tax_inputs(situation, default_period):
    """Keep the supplied entries of sparse annual Oregon kicker tax inputs."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict):
        return

    public_vars = {pub for pub, _ in OR_KICKER_CANONICAL_VARIABLES}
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
    if not has_axis and not has_unit_input:
        return
    _complete_tax_units(situation, tax_units)
    if len(tax_units) < 2 and has_axis:
        return

    for public_var, reported_var in OR_KICKER_CANONICAL_VARIABLES:
        _move_sparse_variable(
            situation, tax_units, default_period, public_var, reported_var
        )


def resolve_buffered_or_kicker_years(sub_buf):
    """Resolve a SimulationBuilder input_buffer dict for an OR kicker variable
    into per-year arrays matching Core's key_period_size execution order."""
    entries = []
    for bk, arr in sub_buf.items():
        ys = oregon_kicker_target_years(bk)
        if not ys:
            continue
        bp = as_period(bk)
        raw_arr = np.asarray(arr)
        is_f32 = raw_arr.dtype == np.float32
        entries.append(
            (key_period_size(bp), bp, ys, raw_arr.astype(np.float64), is_f32)
        )
    entries.sort(key=lambda item: item[0])
    resolved = {}
    for _ord, bp, ys, arr, is_f32 in entries:
        if bp.unit == YEAR:
            yr = ys[0]
            if yr in resolved:
                resolved[yr] = np.where(
                    arr > OR_MISSING_REPORTED_THRESHOLD,
                    arr.astype(np.float32),
                    resolved[yr],
                )
            else:
                resolved[yr] = arr.astype(np.float32)
            continue
        count = len(arr)
        per_yr = {
            yr: (
                resolved[yr].copy()
                if yr in resolved
                else np.full(count, OR_MISSING_REPORTED_SENTINEL, dtype=np.float32)
            )
            for yr in ys
        }
        for i in range(count):
            total_i = float(arr[i])
            if total_i <= OR_MISSING_REPORTED_THRESHOLD:
                continue
            known_vals = []
            missing_yrs = []
            for yr in ys:
                if (
                    yr in resolved
                    and float(resolved[yr][i]) > OR_MISSING_REPORTED_THRESHOLD
                ):
                    known_vals.append(float(np.float32(resolved[yr][i])))
                else:
                    missing_yrs.append(yr)
            if not missing_yrs:
                continue
            if known_vals and _matches_core_float_total(
                total_i, known_vals, is_float32=is_f32
            ):
                share_i = np.float32(0.0)
            else:
                share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
            for yr in missing_yrs:
                per_yr[yr][i] = share_i
        for yr in ys:
            resolved[yr] = per_yr[yr]
    return resolved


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
    count = len(total)

    existing_map = {
        yr: (
            get_stored_input(holder, yr, eff_branch)
            if (written is None or (id(holder), eff_branch, str(yr)) in written)
            else None
        )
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
                total_i, known_vals, is_float32=is_f32
            ):
                share_i = np.float32(0.0)
            else:
                share_i = np.float32((total_i - sum(known_vals)) / len(missing_yrs))
            for yr in missing_yrs:
                per_yr_arrs[yr][i] = share_i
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


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
