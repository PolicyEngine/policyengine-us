"""Precision residual capture and sparse override preprocessing for LTSS MN inputs."""

from contextvars import ContextVar
from copy import deepcopy
from functools import wraps

import numpy as np
from policyengine_core import periods as pe_periods
from policyengine_core.holders import Holder
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import eval_expression

_IN_BUILDER_LOAD = ContextVar("_ltss_mn_in_builder_load", default=False)

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_medically_needy_expenses": (
        "medicaid_ltss_medically_needy_expenses_precision_residual"
    ),
    "medicaid_ltss_cost_of_care": "medicaid_ltss_cost_of_care_precision_residual",
    "medicaid_ltss_countable_income_override": (
        "medicaid_ltss_countable_income_precision_residual"
    ),
    "medicaid_ltss_countable_income": (
        "medicaid_ltss_countable_income_precision_residual"
    ),
    "va_medicaid_ltss_home_tax_assessed_value": (
        "va_medicaid_ltss_home_tax_assessed_value_precision_residual"
    ),
}

# When both a direct gross input and its reported gross input are supplied for
# the same person and period, the direct gross input takes precedence and its
# residual (even 0.0) must not be overwritten by the reported input's residual.
DIRECT_GROSS_SUPERSEDES = {
    "medicaid_ltss_reported_gross_unearned_income": "medicaid_ltss_gross_unearned_income",
    "medicaid_ltss_reported_gross_earned_income": "medicaid_ltss_gross_earned_income",
}

CARRY_FORWARD_MONTHLY_VARS = (
    "medicaid_ltss_reported_gross_unearned_income",
    "medicaid_ltss_reported_gross_earned_income",
    "medicaid_ltss_cost_of_care",
    "medicaid_ltss_state_local_needs_based_assistance",
    "medicaid_ltss_needs_based_income",
)

COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
MN_EXPENSES_VAR = "medicaid_ltss_medically_needy_expenses"
MN_EXPENSES_MARKER_VAR = "medicaid_ltss_medically_needy_expenses_explicit_marker"


def _is_2026_or_later(period_str):
    try:
        return str(pe_periods.period(str(period_str)).start) >= "2026-01-01"
    except Exception:
        return False


def _scalar_residual(val):
    if val is None or isinstance(val, bool):
        return 0.0
    try:
        if isinstance(val, str):
            val = eval_expression(val)
        v64 = float(val)
        if not np.isfinite(v64):
            return 0.0
        v32_64 = float(np.float32(v64))
        diff = v64 - v32_64
        return float(np.float32(diff)) if np.isfinite(diff) else 0.0
    except (TypeError, ValueError, OverflowError, SyntaxError):
        return 0.0


def _to_float64_array(raw):
    if isinstance(raw, str):
        raw = eval_expression(raw)
    arr = np.asarray(raw)
    if arr.dtype.kind in "OSU":
        evaluated = [
            float(eval_expression(x)) if isinstance(x, str) else float(x)
            for x in arr.flat
        ]
        return np.array(evaluated, dtype=np.float64).reshape(arr.shape)
    return arr.astype(np.float64)


def _period_dict(raw_val, default_period):
    if isinstance(raw_val, dict):
        return {str(k): v for k, v in raw_val.items() if v is not None}
    if raw_val is not None and default_period is not None:
        return {str(default_period): raw_val}
    return {}


def preprocess_ltss_mn_situation(situation, default_period=None):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit 2026+ per-person medicaid_ltss_countable_income inputs
       into medicaid_ltss_countable_income_override so Core does not skip the
       derived formula for non-overridden rows in mixed-person simulations
       (leaving pre-2026 periods intact).
    2. Preserve per-person carry-forward across multi-period monthly LTSS
       inputs when another household supplies a later month.
    3. Record explicit input months for medicaid_ltss_medically_needy_expenses
       so VA/PA do not carry one-time expenses across months while WA retains
       recurring-expense carry-forward.
    4. Compute float64-minus-float32 precision residuals for currency inputs
       and 1- or 2-point axes so cent-exact thresholds above $131,072 are
       preserved automatically.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    axes = situation.get("axes")
    ci_in_axes = False
    has_relevant_axis = False
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if not isinstance(ax, dict):
                    continue
                ax_name = ax.get("name")
                if ax_name == COUNTABLE_INCOME_VAR:
                    ci_in_axes = True
                if ax_name in PRECISION_RESIDUAL_MAP or ax_name == MN_EXPENSES_VAR:
                    has_relevant_axis = True
    relevant_keys = (
        set(PRECISION_RESIDUAL_MAP)
        | set(CARRY_FORWARD_MONTHLY_VARS)
        | {COUNTABLE_INCOME_VAR, MN_EXPENSES_VAR}
    )
    needs_copy = has_relevant_axis
    if not needs_copy:
        for p_data in people.values():
            if isinstance(p_data, dict) and any(k in p_data for k in relevant_keys):
                needs_copy = True
                break
    if not needs_copy:
        return situation
    out = deepcopy(situation)
    out_people = out["people"]
    person_keys = list(out_people.keys())
    out_axes = out.get("axes")
    axes_list = None
    axes_changed = False
    if isinstance(out_axes, (list, tuple)):
        axes_list = [
            [dict(ax) if isinstance(ax, dict) else ax for ax in dim]
            if isinstance(dim, (list, tuple))
            else dim
            for dim in out_axes
        ]

    # 1. Record explicit input months for medicaid_ltss_medically_needy_expenses
    #    BEFORE carry-forward expansion so VA/PA only deduct explicit months
    #    while WA preserves recurring-expense carry-forward even in mixed batches.
    exp_all_periods = set()
    exp_person_periods = {}
    for pid, p_data in out_people.items():
        if not isinstance(p_data, dict) or MN_EXPENSES_VAR not in p_data:
            continue
        supplied = set()
        for raw_p in _period_dict(p_data[MN_EXPENSES_VAR], default_period):
            try:
                cp = str(pe_periods.period(raw_p))
            except Exception:
                cp = raw_p
            supplied.add(cp)
        exp_person_periods[pid] = supplied
        exp_all_periods.update(supplied)
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if isinstance(ax, dict) and ax.get("name") == MN_EXPENSES_VAR:
                    ax_p = ax.get("period") or default_period
                    ax_idx = ax.get("index", 0)
                    if (
                        ax_p is not None
                        and isinstance(ax_idx, (int, np.integer))
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        try:
                            cp = str(pe_periods.period(str(ax_p)))
                        except Exception:
                            cp = str(ax_p)
                        exp_all_periods.add(cp)
                        exp_person_periods.setdefault(
                            person_keys[int(ax_idx)], set()
                        ).add(cp)
    if exp_all_periods:
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict):
                continue
            supplied = exp_person_periods.get(pid, set())
            m_dict = (
                dict(p_data[MN_EXPENSES_MARKER_VAR])
                if isinstance(p_data.get(MN_EXPENSES_MARKER_VAR), dict)
                else {}
            )
            for cp in exp_all_periods:
                m_dict[cp] = cp in supplied
            p_data[MN_EXPENSES_MARKER_VAR] = m_dict

    # 2. Preserve per-person carry-forward for monthly LTSS inputs when >= 2
    #    periods exist across people so an unrelated household's later-month
    #    entry does not pad another person with default_value.
    for var_key in CARRY_FORWARD_MONTHLY_VARS + (MN_EXPENSES_VAR,):
        all_p_objs = set()
        per_person_maps = {}
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict) or var_key not in p_data:
                continue
            p_map = {}
            for raw_p, v in _period_dict(p_data[var_key], default_period).items():
                try:
                    p_obj = pe_periods.period(raw_p)
                    p_map[p_obj] = (raw_p, v)
                    all_p_objs.add(p_obj)
                except Exception:
                    pass
            if p_map:
                per_person_maps[pid] = p_map
        swept_targets = set()
        if axes_list is not None:
            for dim in axes_list:
                if not isinstance(dim, list):
                    continue
                for ax in dim:
                    if isinstance(ax, dict) and ax.get("name") == var_key:
                        ax_p = ax.get("period") or default_period
                        ax_idx = ax.get("index", 0)
                        if (
                            ax_p is not None
                            and isinstance(ax_idx, (int, np.integer))
                            and not isinstance(ax_idx, bool)
                            and 0 <= int(ax_idx) < len(person_keys)
                        ):
                            try:
                                p_obj = pe_periods.period(str(ax_p))
                                all_p_objs.add(p_obj)
                                swept_targets.add((person_keys[int(ax_idx)], p_obj))
                            except Exception:
                                pass
        if len(all_p_objs) >= 2:
            sorted_ps = sorted(all_p_objs, key=lambda p: p.start)
            for pid, p_map in per_person_maps.items():
                p_data = out_people[pid]
                raw_v = p_data.get(var_key)
                out_d = _period_dict(raw_v, default_period)
                changed = False
                for target_p in sorted_ps:
                    if target_p in p_map or (pid, target_p) in swept_targets:
                        continue
                    earlier = [ep for ep in p_map.keys() if ep.start < target_p.start]
                    if earlier:
                        latest_ep = max(earlier, key=lambda ep: ep.start)
                        _, carry_val = p_map[latest_ep]
                        out_d[str(target_p)] = carry_val
                        p_map[target_p] = (str(target_p), carry_val)
                        changed = True
                if changed:
                    p_data[var_key] = out_d

    # 3. Redirect 2026+ per-person medicaid_ltss_countable_income inputs and
    #    capture float64-minus-float32 precision residuals.
    for p_data in out_people.values():
        if not isinstance(p_data, dict):
            continue
        if not ci_in_axes and COUNTABLE_INCOME_VAR in p_data:
            raw_val = p_data[COUNTABLE_INCOME_VAR]
            if isinstance(raw_val, dict):
                pre_2026 = {}
                ge_2026 = {}
                for k, v in raw_val.items():
                    if _is_2026_or_later(k):
                        ge_2026[k] = v
                    else:
                        pre_2026[k] = v
                if ge_2026:
                    if pre_2026:
                        p_data[COUNTABLE_INCOME_VAR] = pre_2026
                    else:
                        p_data.pop(COUNTABLE_INCOME_VAR)
                    if COUNTABLE_INCOME_OVERRIDE_VAR not in p_data:
                        p_data[COUNTABLE_INCOME_OVERRIDE_VAR] = ge_2026
                    elif isinstance(p_data[COUNTABLE_INCOME_OVERRIDE_VAR], dict):
                        for k, v in ge_2026.items():
                            p_data[COUNTABLE_INCOME_OVERRIDE_VAR].setdefault(k, v)
            elif default_period is None or _is_2026_or_later(default_period):
                p_data.pop(COUNTABLE_INCOME_VAR)
                if COUNTABLE_INCOME_OVERRIDE_VAR not in p_data:
                    p_data[COUNTABLE_INCOME_OVERRIDE_VAR] = raw_val

        # Compute residuals: direct gross inputs take precedence over reported
        # gross inputs for the same person and period.
        for var_name, res_name in PRECISION_RESIDUAL_MAP.items():
            if var_name not in p_data:
                continue
            superseding_var = DIRECT_GROSS_SUPERSEDES.get(var_name)
            superseded_periods = set()
            if superseding_var is not None and superseding_var in p_data:
                sup_raw = p_data[superseding_var]
                if isinstance(sup_raw, dict):
                    superseded_periods = {
                        str(k) for k, v in sup_raw.items() if v is not None
                    }
                elif sup_raw is not None:
                    # Scalar direct gross supersedes scalar/default reported gross.
                    if default_period is not None:
                        superseded_periods = {str(default_period)}
                    else:
                        continue
            raw_val = p_data[var_name]
            if isinstance(raw_val, dict):
                res_dict = (
                    dict(p_data.get(res_name, {}))
                    if isinstance(p_data.get(res_name), dict)
                    else {}
                )
                for k, v in raw_val.items():
                    if str(k) in superseded_periods:
                        continue
                    r = _scalar_residual(v)
                    if r != 0.0 or k not in res_dict:
                        res_dict[k] = r
                if res_dict:
                    p_data[res_name] = res_dict
            else:
                if (
                    default_period is not None
                    and str(default_period) in superseded_periods
                ):
                    continue
                r = _scalar_residual(raw_val)
                if r != 0.0:
                    p_data[res_name] = r

    # 4. Append parallel residual axes for 1- or 2-point precision axes.
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in list(dim):
                if not isinstance(ax, dict):
                    continue
                ax_name = ax.get("name")
                res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                if res_name is None:
                    continue
                sup_var = DIRECT_GROSS_SUPERSEDES.get(ax_name)
                if sup_var is not None:
                    ax_idx = ax.get("index", 0)
                    ax_p = ax.get("period") or default_period
                    if (
                        isinstance(ax_idx, (int, np.integer))
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        target_p_data = out_people.get(person_keys[int(ax_idx)], {})
                        if isinstance(target_p_data, dict) and sup_var in target_p_data:
                            sup_raw = target_p_data[sup_var]
                            if isinstance(sup_raw, dict):
                                if ax_p is not None and str(ax_p) in {
                                    str(k) for k, v in sup_raw.items() if v is not None
                                }:
                                    continue
                            elif sup_raw is not None:
                                continue
                ax_cnt = ax.get("count", 1)
                ax_min = ax.get("min")
                ax_max = ax.get("max", ax_min)
                if ax_min is None or ax_cnt not in (1, 2):
                    continue
                r_min = _scalar_residual(ax_min)
                r_max = _scalar_residual(ax_max) if ax_cnt == 2 else r_min
                if r_min != 0.0 or r_max != 0.0:
                    res_ax = {
                        **ax,
                        "name": res_name,
                        "min": r_min,
                        "max": r_max,
                    }
                    dim.append(res_ax)
                    axes_changed = True
    if axes_changed and axes_list is not None:
        out["axes"] = axes_list
    return out


def install_ltss_mn_input_hooks():
    """Capture float64-minus-float32 precision residuals and markers on post-build set_input calls."""
    build_from_entities = SimulationBuilder.build_from_entities
    if not getattr(build_from_entities, "_tracks_ltss_mn_builder_load", False):

        @wraps(build_from_entities)
        def wrapped_build_from_entities(self, *args, **kwargs):
            token = _IN_BUILDER_LOAD.set(True)
            try:
                return build_from_entities(self, *args, **kwargs)
            finally:
                _IN_BUILDER_LOAD.reset(token)

        wrapped_build_from_entities._tracks_ltss_mn_builder_load = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    set_input = Holder.set_input
    if getattr(set_input, "_captures_ltss_mn_precision", False):
        return

    @wraps(set_input)
    def set_input_with_ltss_precision(holder, period, array, branch_name="default"):
        var_name = holder.variable.name
        res_name = PRECISION_RESIDUAL_MAP.get(var_name)
        residual = None
        arr64 = None
        post_build = not _IN_BUILDER_LOAD.get() and not holder.variable.is_neutralized
        if res_name is not None and post_build:
            try:
                arr64 = _to_float64_array(array)
                arr32_64 = arr64.astype(np.float32).astype(np.float64)
                diff = arr64 - arr32_64
                diff = np.where(np.isfinite(diff), diff, 0.0)
                residual = diff.astype(np.float32)
            except (TypeError, ValueError, OverflowError, SyntaxError):
                residual = None
        result = set_input(holder, period, array, branch_name)
        sim = getattr(holder, "simulation", None)
        if sim is not None and post_build:
            try:
                period_obj = pe_periods.period(period)
            except Exception:
                period_obj = period
            if residual is not None and res_name in sim.tax_benefit_system.variables:
                # Do not overwrite direct gross residual with reported gross residual.
                skip_res = False
                sup_var = DIRECT_GROSS_SUPERSEDES.get(var_name)
                if sup_var is not None and sup_var in sim.tax_benefit_system.variables:
                    sup_h = sim.get_holder(sup_var)
                    if sup_h is not None and period_obj in sup_h.get_input_periods(
                        branch_name=branch_name
                    ):
                        skip_res = True
                if not skip_res:
                    res_holder = sim.get_holder(res_name)
                    if not res_holder.variable.is_neutralized:
                        set_input(res_holder, period, residual, branch_name)
            if (
                var_name == MN_EXPENSES_VAR
                and MN_EXPENSES_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                mk_holder = sim.get_holder(MN_EXPENSES_MARKER_VAR)
                if not mk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    set_input(mk_holder, period, np.ones(n_p, dtype=bool), branch_name)
            if (
                var_name == COUNTABLE_INCOME_VAR
                and arr64 is not None
                and _is_2026_or_later(str(period_obj))
                and COUNTABLE_INCOME_OVERRIDE_VAR in sim.tax_benefit_system.variables
            ):
                ov_holder = sim.get_holder(COUNTABLE_INCOME_OVERRIDE_VAR)
                if not ov_holder.variable.is_neutralized:
                    set_input(
                        ov_holder,
                        period,
                        arr64.astype(np.float32),
                        branch_name,
                    )
            if (
                var_name == COUNTABLE_INCOME_VAR
                or var_name in PRECISION_RESIDUAL_MAP
                or var_name in CARRY_FORWARD_MONTHLY_VARS
                or var_name == MN_EXPENSES_VAR
            ):
                invalidate_periods = [period_obj]
                if getattr(period_obj, "unit", None) == pe_periods.MONTH:
                    invalidate_periods = [
                        period_obj.offset(rel, "month") for rel in range(-5, 6)
                    ]
                for dep in (
                    "medicaid_ltss_gross_unearned_income",
                    "medicaid_ltss_gross_earned_income",
                    "medicaid_ltss_qit_adjusted_unearned_income",
                    "medicaid_ltss_qit_adjusted_earned_income",
                    "medicaid_ltss_qit_adjusted_needs_based_income",
                    "medicaid_ltss_qit_adjusted_income",
                    "medicaid_ltss_individual_countable_income",
                    "medicaid_ltss_countable_income",
                    "medicaid_ltss_financial_pathway",
                    "is_medicaid_ltss_income_eligible",
                    "medicaid_ltss_csra_resource_eligible",
                    "is_medicaid_ltss_financial_threshold_eligible",
                ):
                    if dep in sim.tax_benefit_system.variables:
                        dep_h = sim.get_holder(dep)
                        if dep_h is not None:
                            dep_inputs = set(
                                dep_h.get_input_periods(branch_name=branch_name)
                            )
                            for p_del in invalidate_periods:
                                if p_del not in dep_inputs:
                                    dep_h.delete_arrays(p_del)
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision
