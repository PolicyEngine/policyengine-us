from collections import defaultdict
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
OR_REPORTED_INPUT_COMPANIONS = {
    OR_TAX_BEFORE_CREDITS: REPORTED_OR_TAX_BEFORE_CREDITS,
    OR_PRIOR_YEAR_TAX: REPORTED_OR_PRIOR_YEAR_TAX,
}
OR_KICKER_CANONICAL_VARIABLES = (
    (OR_TAX_BEFORE_CREDITS, REPORTED_OR_TAX_BEFORE_CREDITS),
    (OR_PRIOR_YEAR_TAX, REPORTED_OR_PRIOR_YEAR_TAX),
    (OR_OTHER_STATE_CREDIT, None),
)


def oregon_kicker_target_years(key):
    """Calendar-year Period list a Core YEAR-variable selector writes into, or None."""
    if isinstance(key, bool):
        return None
    try:
        period = as_period(key)
    except (ValueError, TypeError):
        return None
    if period is None or period.unit not in (DAY, MONTH, YEAR):
        return None
    if period.size < 1 or period.start.day != 1 or period.start.month != 1:
        return None
    if period.unit == YEAR:
        # Core stores multi-year YEAR periods (e.g. year:2023:2) verbatim as
        # aggregate periods without dividing them into calendar years.
        return [period] if period.size == 1 else None
    start = period.start
    end = start.offset(period.size, period.unit)
    is_date = period.unit == DAY and period.size == 1
    is_short_months = period.unit == MONTH and end < start.offset(1, YEAR)
    is_whole_years = end.day == 1 and end.month == 1 and end > start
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
    """Calendar year a single-year Core YEAR-variable selector stores into, or None."""
    years = oregon_kicker_target_years(key)
    if years is not None and len(years) == 1:
        return years[0]
    return None


_annual_period = annual_oregon_kicker_period


def _as_numeric_amount(amount):
    if isinstance(amount, (bool, np.bool_)):
        return None
    if isinstance(amount, (int, float, np.number)):
        val = float(amount)
        return val if math.isfinite(val) else None
    if isinstance(amount, str):
        try:
            val = float(amount)
            return val if math.isfinite(val) else None
        except ValueError:
            try:
                evaluated = eval_expression(amount)
            except Exception:
                return None
            if isinstance(evaluated, np.ndarray):
                if evaluated.ndim != 0 or evaluated.dtype == np.bool_:
                    return None
                evaluated = evaluated.item()
            if isinstance(evaluated, (bool, np.bool_)):
                return None
            if isinstance(evaluated, (int, float, np.number)):
                val = float(evaluated)
                return val if math.isfinite(val) else None
    return None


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


def _rewrite_axes_for_variable(situation, default_period, public_var, reported_var):
    axes = situation.get("axes")
    if not isinstance(axes, list):
        return set()
    target_var = reported_var if reported_var is not None else public_var
    axis_periods = set()
    for group_idx, group in enumerate(axes):
        if not isinstance(group, list):
            continue
        new_group = []
        changed = False
        for axis in group:
            if not isinstance(axis, dict) or axis.get("name") != public_var:
                new_group.append(axis)
                continue
            raw_period = axis.get("period")
            eff_period = default_period if raw_period is None else raw_period
            years = oregon_kicker_target_years(eff_period)
            if years is None:
                new_group.append(axis)
                continue
            changed = True
            axis_periods.update(years)
            if len(years) == 1:
                ax_copy = dict(axis)
                ax_copy["name"] = target_var
                ax_copy["period"] = str(years[0])
                new_group.append(ax_copy)
            else:
                count = axis.get("count")
                min_val = _as_numeric_amount(axis.get("min"))
                raw_max = (
                    axis.get("max", axis.get("min")) if count == 1 else axis.get("max")
                )
                max_val = _as_numeric_amount(raw_max)
                if min_val is not None and max_val is not None:
                    n_years = len(years)
                    for yr in years:
                        ax_yr = dict(axis)
                        ax_yr["name"] = target_var
                        ax_yr["period"] = str(yr)
                        ax_yr["min"] = min_val / n_years
                        if "max" in ax_yr or count != 1:
                            ax_yr["max"] = max_val / n_years
                        new_group.append(ax_yr)
                else:
                    ax_copy = dict(axis)
                    ax_copy["name"] = target_var
                    new_group.append(ax_copy)
        if changed:
            axes[group_idx] = new_group
    return axis_periods


def _resolve_unit_reports(reports):
    """Resolve one tax unit's period map using Core's key_period_size order."""
    parsed = []
    for key, amount in reports.items():
        if amount is None:
            continue
        years = oregon_kicker_target_years(key)
        if years is None:
            continue
        orig_period = as_period(key)
        # Match Core's SimulationBuilder._input_key -> _buffer_period.
        buf_period = as_period(str(orig_period))
        parsed.append((buf_period, key, years, amount))
    # Python's Timsort is stable, matching Core's finalize_variables_init order.
    parsed.sort(key=lambda item: key_period_size(item[0]))

    resolved = {}
    key_years = {}
    non_canonical_years = set()
    conflicted_years = set()

    for buf_period, key, years, amount in parsed:
        if buf_period.unit == YEAR:
            # Same-unit YEAR inputs call Holder._set directly and overwrite
            # any value already written by a shorter-unit period.
            yr = years[0]
            resolved[yr] = amount
            key_years[key] = [yr]
            if str(key) != str(yr):
                non_canonical_years.add(yr)
            continue

        num_amount = _as_numeric_amount(amount)
        if num_amount is None:
            continue

        known_sum = 0.0
        missing_years = []
        can_eval = True
        for yr in years:
            if yr in resolved:
                known_val = _as_numeric_amount(resolved[yr])
                if known_val is None:
                    can_eval = False
                    break
                known_sum += known_val
            else:
                missing_years.append(yr)

        if not can_eval:
            conflicted_years.update(years)
            continue

        if missing_years:
            share = (num_amount - known_sum) / len(missing_years)
            for yr in missing_years:
                resolved[yr] = share
            key_years[key] = list(years)
            if len(years) > 1 or str(key) != str(years[0]):
                non_canonical_years.update(years)
        else:
            if math.isclose(num_amount, known_sum, rel_tol=1e-6, abs_tol=1e-6):
                key_years[key] = list(years)
                non_canonical_years.update(years)
            else:
                # Inconsistent non-YEAR input: leave conflicting keys intact
                # so Core raises PeriodMismatchError identically.
                conflicted_years.update(years)

    if conflicted_years:
        # Transitively exclude any keys sharing a year with a conflicted entry.
        changed = True
        while changed:
            changed = False
            for k, yrs in list(key_years.items()):
                if any(yr in conflicted_years for yr in yrs):
                    before = len(conflicted_years)
                    conflicted_years.update(yrs)
                    del key_years[k]
                    if len(conflicted_years) > before:
                        changed = True
        for yr in conflicted_years:
            resolved.pop(yr, None)
            non_canonical_years.discard(yr)

    year_to_keys = defaultdict(set)
    for k, yrs in key_years.items():
        for yr in yrs:
            year_to_keys[yr].add(k)

    return resolved, year_to_keys, non_canonical_years


def _move_sparse_variable(
    situation, tax_units, default_period, public_var, reported_var
):
    has_axis = any(
        isinstance(axis, dict) and axis.get("name") == public_var
        for group in situation.get("axes") or ()
        if isinstance(group, list)
        for axis in group
    )
    if not has_axis and not any(
        isinstance(tax_unit, dict) and public_var in tax_unit
        for tax_unit in tax_units.values()
    ):
        return

    axis_periods = _rewrite_axes_for_variable(
        situation, default_period, public_var, reported_var
    )

    reports_by_period = defaultdict(list)
    unit_entries = {}
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        raw_reports = tax_unit[public_var]
        if isinstance(raw_reports, dict):
            reports = raw_reports.copy()
        elif default_period is not None:
            reports = {default_period: raw_reports}
        else:
            continue

        resolved, year_to_keys, non_canonical_years = _resolve_unit_reports(reports)
        if resolved:
            unit_entries[id(tax_unit)] = (
                tax_unit,
                reports,
                year_to_keys,
                non_canonical_years,
            )
            for yr, amount in resolved.items():
                reports_by_period[yr].append(
                    (tax_unit, amount, yr in non_canonical_years)
                )

    modified_units = set()
    for period, reports in reports_by_period.items():
        reporting_units = {id(tax_unit) for tax_unit, _, _ in reports}
        period_str = str(period)
        is_sparse = reported_var is not None and (
            len(reporting_units) < len(tax_units) or period in axis_periods
        )
        needs_canonicalize = any(non_canon for _, _, non_canon in reports)
        if not is_sparse and not needs_canonicalize:
            continue
        for tax_unit, amount, _ in reports:
            uid = id(tax_unit)
            _, tax_inputs, year_to_keys, _ = unit_entries[uid]
            for old_key in year_to_keys.get(period, ()):
                tax_inputs.pop(old_key, None)
            if is_sparse:
                store_amount = amount
                if public_var == OR_PRIOR_YEAR_TAX:
                    num_val = _as_numeric_amount(store_amount)
                    if num_val is not None and num_val < 0:
                        store_amount = 0.0
                tax_unit.setdefault(reported_var, {})[period_str] = store_amount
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
        if isinstance(group, list)
        for axis in group
    )
    has_unit_input = any(
        isinstance(tax_unit, dict) and any(v in tax_unit for v in public_vars)
        for tax_unit in tax_units.values()
    )
    if not has_axis and not has_unit_input:
        return
    _complete_tax_units(situation, tax_units)
    if len(tax_units) < 2:
        return

    for public_var, reported_var in OR_KICKER_CANONICAL_VARIABLES:
        _move_sparse_variable(
            situation, tax_units, default_period, public_var, reported_var
        )


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
