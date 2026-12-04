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
_CURRENT_BUILD_META = ContextVar("_ltss_mn_build_meta", default=None)

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_gross_unearned_income_override_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income_override": (
        "medicaid_ltss_gross_unearned_income_override_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_gross_earned_income_override_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income_override": (
        "medicaid_ltss_gross_earned_income_override_precision_residual"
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

DIRECT_GROSS_OVERRIDE_MAP = {
    "medicaid_ltss_gross_unearned_income": "medicaid_ltss_gross_unearned_income_override",
    "medicaid_ltss_gross_earned_income": "medicaid_ltss_gross_earned_income_override",
}

CARRY_FORWARD_MONTHLY_VARS = (
    "medicaid_ltss_reported_gross_unearned_income",
    "medicaid_ltss_reported_gross_earned_income",
    "medicaid_ltss_cost_of_care",
    "medicaid_ltss_state_local_needs_based_assistance",
    "medicaid_ltss_needs_based_income",
    "va_medicaid_ltss_home_tax_assessed_value",
    "medicaid_ltss_home_market_value",
    "medicaid_ltss_home_encumbrances",
    "medicaid_ltss_home_ownership_share",
)

INVALIDATION_TRIGGER_VARS = (
    set(PRECISION_RESIDUAL_MAP)
    | set(CARRY_FORWARD_MONTHLY_VARS)
    | {
        "medicaid_ltss_countable_income",
        "medicaid_ltss_medically_needy_expenses",
        "va_aid_and_attendance_income",
        "medicaid_ltss_va_aid_and_attendance_income",
        "medicaid_ltss_excluded_non_income",
        "medicaid_ltss_impairment_related_work_expenses",
        "medicaid_ltss_excluded_impairment_related_work_expenses",
        "medicaid_ltss_home_market_value",
        "medicaid_ltss_home_market_value_cents",
        "medicaid_ltss_home_encumbrances",
        "medicaid_ltss_home_encumbrances_cents",
        "medicaid_ltss_home_ownership_share",
        "medicaid_ltss_home_occupied_by_spouse",
        "medicaid_ltss_home_occupied_by_child_under_21",
        "medicaid_ltss_home_occupied_by_blind_or_disabled_child",
        "medicaid_ltss_grandfathered_pre_2006_home_equity",
        "medicaid_ltss_is_hospital_inpatient",
        "medicaid_ltss_is_initial_eligibility_determination",
        "pa_medicaid_ltss_mno_budget_months",
        "pa_medicaid_ltss_mno_budget_start_offset",
        "pa_medicaid_ltss_mno_shortened_budget_permitted",
    }
)

INVALIDATED_DEPENDENT_VARS = (
    "medicaid_ltss_va_aid_and_attendance_income",
    "medicaid_ltss_excluded_impairment_related_work_expenses",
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
    "medicaid_ltss_home_equity_eligible",
    "is_medicaid_ltss_financial_threshold_eligible",
)

COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
MN_EXPENSES_VAR = "medicaid_ltss_medically_needy_expenses"
MN_EXPENSES_MARKER_VAR = "medicaid_ltss_medically_needy_expenses_explicit_marker"


def _canon_period_str(p_val):
    try:
        return str(pe_periods.period(str(p_val)))
    except Exception:
        return str(p_val)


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
       and sparse direct medicaid_ltss_gross_{unearned,earned}_income inputs
       into per-person override variables so Core does not skip the derived
       formula for non-overridden rows in mixed-person simulations.
    2. Preserve per-person carry-forward across multi-period monthly LTSS
       inputs when another household supplies a later month (recording
       synthesized carry-forward slots for post-build set_input propagation).
    3. Record explicit input months for medicaid_ltss_medically_needy_expenses
       so VA/PA do not carry one-time expenses across months while WA retains
       recurring-expense carry-forward.
    4. Compute float64-minus-float32 precision residuals for currency inputs
       (exact axis residuals for any count >= 1 are computed in expand_axes).
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    axes = situation.get("axes")
    axes_var_names = set()
    has_relevant_axis = False
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if not isinstance(ax, dict):
                    continue
                ax_name = ax.get("name")
                if ax_name:
                    axes_var_names.add(ax_name)
                if ax_name in PRECISION_RESIDUAL_MAP or ax_name == MN_EXPENSES_VAR:
                    has_relevant_axis = True
    ci_in_axes = COUNTABLE_INCOME_VAR in axes_var_names
    relevant_keys = (
        set(PRECISION_RESIDUAL_MAP)
        | set(CARRY_FORWARD_MONTHLY_VARS)
        | set(DIRECT_GROSS_OVERRIDE_MAP)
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
            supplied.add(_canon_period_str(raw_p))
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
                        cp = _canon_period_str(ax_p)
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
    synth_carry = []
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
                p_idx = person_keys.index(pid)
                p_data = out_people[pid]
                raw_v = p_data.get(var_key)
                out_d = _period_dict(raw_v, default_period)
                explicit_ps = set(p_map.keys())
                changed = False
                for target_p in sorted_ps:
                    if target_p in p_map or (pid, target_p) in swept_targets:
                        continue
                    earlier = [ep for ep in explicit_ps if ep.start < target_p.start]
                    if earlier:
                        latest_ep = max(earlier, key=lambda ep: ep.start)
                        _, carry_val = p_map[latest_ep]
                        out_d[str(target_p)] = carry_val
                        p_map[target_p] = (str(target_p), carry_val)
                        synth_carry.append((var_key, p_idx, target_p, latest_ep))
                        changed = True
                if changed:
                    p_data[var_key] = out_d

    meta = _CURRENT_BUILD_META.get()
    if meta is not None and synth_carry:
        meta["synth_carry"] = synth_carry

    # 3. Redirect 2026+ per-person medicaid_ltss_countable_income inputs and
    #    sparse direct gross inputs into per-person override variables, then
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
                        ge_2026[_canon_period_str(k)] = v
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

        for gross_var, gross_ov_var in DIRECT_GROSS_OVERRIDE_MAP.items():
            if gross_var in axes_var_names or gross_var not in p_data:
                continue
            raw_val = p_data.pop(gross_var)
            if isinstance(raw_val, dict):
                canon_d = {
                    _canon_period_str(k): v for k, v in raw_val.items() if v is not None
                }
                if canon_d:
                    if gross_ov_var not in p_data:
                        p_data[gross_ov_var] = canon_d
                    elif isinstance(p_data[gross_ov_var], dict):
                        for k, v in canon_d.items():
                            p_data[gross_ov_var].setdefault(k, v)
            elif raw_val is not None:
                if gross_ov_var not in p_data:
                    p_data[gross_ov_var] = raw_val

        for var_name, res_name in PRECISION_RESIDUAL_MAP.items():
            if var_name not in p_data:
                continue
            raw_val = p_data[var_name]
            if isinstance(raw_val, dict):
                res_dict = (
                    dict(p_data.get(res_name, {}))
                    if isinstance(p_data.get(res_name), dict)
                    else {}
                )
                for k, v in raw_val.items():
                    if v is None:
                        continue
                    ck = _canon_period_str(k)
                    r = _scalar_residual(v)
                    if r != 0.0 or ck not in res_dict:
                        res_dict[ck] = r
                if res_dict:
                    p_data[res_name] = res_dict
            elif raw_val is not None:
                r = _scalar_residual(raw_val)
                if r != 0.0:
                    p_data[res_name] = r

    return out


def _evict_fast_cache(sim, dep_name, period_obj=None):
    fc = getattr(sim, "_fast_cache", None)
    if not isinstance(fc, dict) or not fc:
        return
    to_del = []
    for k in fc:
        if isinstance(k, tuple) and len(k) >= 2 and k[0] == dep_name:
            if period_obj is None or k[1] == period_obj:
                to_del.append(k)
    for k in to_del:
        fc.pop(k, None)


def _invalidate_ltss_dependents(sim, period_obj, branch_name="default"):
    min_start = None
    explicit_periods = set()
    if getattr(period_obj, "unit", None) == pe_periods.MONTH:
        for rel in range(-5, 6):
            explicit_periods.add(period_obj.offset(rel, "month"))
        min_start = period_obj.offset(-5, "month").start
    elif getattr(period_obj, "unit", None) == pe_periods.YEAR:
        yr = period_obj.start.year
        for m in range(1, 13):
            explicit_periods.add(pe_periods.period(f"{yr}-{m:02d}"))
        min_start = pe_periods.period(f"{yr - 1}-08").start
    else:
        explicit_periods.add(period_obj)

    for dep in INVALIDATED_DEPENDENT_VARS:
        if dep not in sim.tax_benefit_system.variables:
            continue
        dep_h = sim.get_holder(dep)
        if dep_h is None:
            continue
        dep_inputs = set(dep_h.get_input_periods(branch_name=branch_name))
        # Collect all periods to delete: explicit window plus any cached/stored
        # future periods that could carry forward or reference this update.
        periods_to_clear = set(explicit_periods)
        arrays_dict = getattr(dep_h, "_array_by_period", None)
        if isinstance(arrays_dict, dict):
            for stored_p in list(arrays_dict.keys()):
                if min_start is None or getattr(stored_p, "start", None) is None:
                    periods_to_clear.add(stored_p)
                elif stored_p.start >= min_start:
                    periods_to_clear.add(stored_p)
        fc = getattr(sim, "_fast_cache", None)
        if isinstance(fc, dict):
            for k in list(fc.keys()):
                if isinstance(k, tuple) and len(k) >= 2 and k[0] == dep:
                    kp = k[1]
                    if (
                        kp in periods_to_clear
                        or min_start is None
                        or (
                            getattr(kp, "start", None) is not None
                            and kp.start >= min_start
                        )
                    ):
                        if kp not in dep_inputs:
                            fc.pop(k, None)
        for p_del in periods_to_clear:
            if p_del not in dep_inputs:
                dep_h.delete_arrays(p_del)
                _evict_fast_cache(sim, dep, p_del)


def install_ltss_mn_input_hooks():
    """Capture exact float64 residuals (inputs & N-point axes) and invalidate caches."""
    build_from_entities = SimulationBuilder.build_from_entities
    if not getattr(build_from_entities, "_tracks_ltss_mn_builder_load", False):

        @wraps(build_from_entities)
        def wrapped_build_from_entities(self, *args, **kwargs):
            load_tok = _IN_BUILDER_LOAD.set(True)
            meta = {}
            meta_tok = _CURRENT_BUILD_META.set(meta)
            try:
                sim = build_from_entities(self, *args, **kwargs)
                if meta.get("synth_carry"):
                    sim._ltss_synthesized_carry_forward = list(meta["synth_carry"])
                return sim
            finally:
                _IN_BUILDER_LOAD.reset(load_tok)
                _CURRENT_BUILD_META.reset(meta_tok)

        wrapped_build_from_entities._tracks_ltss_mn_builder_load = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    expand_axes = SimulationBuilder.expand_axes
    if not getattr(expand_axes, "_captures_ltss_mn_axis_precision", False):

        @wraps(expand_axes)
        def wrapped_expand_axes(self, *args, **kwargs):
            result = expand_axes(self, *args, **kwargs)
            if not getattr(self, "axes", None):
                return result
            axes_counts = [
                parallel_axes[0]["count"]
                for parallel_axes in self.axes
                if parallel_axes
            ]
            if not axes_counts:
                return result
            cell_count = int(np.prod(axes_counts))
            if len(self.axes) == 1 and len(self.axes[0]):
                parallel_axes = self.axes[0]
                axis_count = parallel_axes[0]["count"]
                for axis in parallel_axes:
                    ax_name = axis.get("name")
                    res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                    if res_name is None:
                        continue
                    if res_name not in self.variable_entities:
                        continue
                    ax_entity = self.get_variable_entity(ax_name)
                    step = self.entity_counts[ax_entity.plural]
                    ax_idx = axis.get("index", 0)
                    ax_p = str(axis.get("period", self.default_period))
                    vals64 = np.linspace(
                        float(axis["min"]),
                        float(axis["max"]),
                        num=axis_count,
                        dtype=np.float64,
                    )
                    res_vals = (
                        vals64 - vals64.astype(np.float32).astype(np.float64)
                    ).astype(np.float32)
                    res_arr = self.get_input(res_name, ax_p)
                    if res_arr is None:
                        res_arr = np.zeros(axis_count * step, dtype=np.float32)
                    elif res_arr.size == step:
                        res_arr = np.tile(res_arr, axis_count).astype(np.float32)
                    else:
                        res_arr = np.array(res_arr, dtype=np.float32, copy=True)
                    res_arr[ax_idx::step] = res_vals
                    self.input_buffer[res_name][ax_p] = res_arr
            else:
                axes_linspaces = [
                    np.linspace(0, c - 1, num=c, dtype=np.float64) for c in axes_counts
                ]
                axes_meshes = np.meshgrid(*axes_linspaces)
                for parallel_axes, mesh in zip(self.axes, axes_meshes):
                    if not parallel_axes:
                        continue
                    axis_count = parallel_axes[0]["count"]
                    for axis in parallel_axes:
                        ax_name = axis.get("name")
                        res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                        if res_name is None:
                            continue
                        ax_entity = self.get_variable_entity(ax_name)
                        if res_name not in ax_entity.tax_benefit_system.variables:
                            continue
                        step = self.entity_counts[ax_entity.plural]
                        ax_idx = axis.get("index", 0)
                        ax_p = str(axis.get("period") or self.default_period)
                        if axis_count == 1:
                            vals64 = np.full(
                                cell_count, float(axis["min"]), dtype=np.float64
                            )
                        else:
                            vals64 = float(axis["min"]) + mesh.reshape(cell_count) * (
                                float(axis["max"]) - float(axis["min"])
                            ) / float(axis_count - 1)
                        res_vals = (
                            vals64 - vals64.astype(np.float32).astype(np.float64)
                        ).astype(np.float32)
                        res_arr = self.get_input(res_name, ax_p)
                        if res_arr is None:
                            res_arr = np.zeros(cell_count * step, dtype=np.float32)
                        elif res_arr.size == step:
                            res_arr = np.tile(res_arr, cell_count).astype(np.float32)
                        else:
                            res_arr = np.array(res_arr, dtype=np.float32, copy=True)
                        res_arr[ax_idx::step] = res_vals
                        self.input_buffer[res_name][ax_p] = res_arr
            return result

        wrapped_expand_axes._captures_ltss_mn_axis_precision = True
        SimulationBuilder.expand_axes = wrapped_expand_axes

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

            # Propagate post-build updates from a source month to any
            # synthetically copied carry-forward months (and detach slots that
            # are explicitly updated post-build).
            synth_list = getattr(sim, "_ltss_synthesized_carry_forward", None)
            if synth_list:
                # 1. Any explicit post-build write to a target period detaches
                #    that slot from its earlier source.
                remaining = []
                to_propagate = []
                for entry in synth_list:
                    e_var, e_idx, e_target, e_source = entry
                    if e_var == var_name and e_target == period_obj:
                        continue
                    remaining.append(entry)
                    if e_var == var_name and e_source == period_obj:
                        to_propagate.append((e_idx, e_target))
                sim._ltss_synthesized_carry_forward = remaining
                if to_propagate:
                    new_arr = np.asarray(holder.get_array(period_obj))
                    new_res = residual
                    by_target = {}
                    for e_idx, e_target in to_propagate:
                        by_target.setdefault(e_target, []).append(e_idx)
                    for e_target, idxs in by_target.items():
                        cur_t = holder.get_array(e_target)
                        if cur_t is not None:
                            upd_t = np.array(cur_t, copy=True)
                            for e_idx in idxs:
                                if e_idx < len(upd_t) and e_idx < len(new_arr):
                                    upd_t[e_idx] = new_arr[e_idx]
                            set_input(holder, e_target, upd_t, branch_name)
                        if (
                            new_res is not None
                            and res_name in sim.tax_benefit_system.variables
                        ):
                            res_h = sim.get_holder(res_name)
                            cur_r = res_h.get_array(e_target)
                            if cur_r is not None:
                                upd_r = np.array(cur_r, copy=True)
                                for e_idx in idxs:
                                    if e_idx < len(upd_r) and e_idx < len(new_res):
                                        upd_r[e_idx] = new_res[e_idx]
                                set_input(res_h, e_target, upd_r, branch_name)

            if residual is not None and res_name in sim.tax_benefit_system.variables:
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
            if var_name in INVALIDATION_TRIGGER_VARS:
                _invalidate_ltss_dependents(sim, period_obj, branch_name=branch_name)
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision
