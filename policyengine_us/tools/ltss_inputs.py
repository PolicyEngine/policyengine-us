"""Synchronize precision residuals and LTSS determination provenance across Core paths."""

from contextvars import ContextVar
from functools import wraps
import math

import numpy as np

from policyengine_core import periods as pe_periods
from policyengine_core.holders import Holder
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import simulation_dumper


_ORIG_HOLDER_SET_INPUT = None


def delete_non_input_periods_preserving_inputs(
    holder, known_periods_to_delete, in_periods, branch_name="default"
):
    """Delete derived cached periods without wiping narrower contained explicit inputs."""
    if not known_periods_to_delete:
        return
    saved_inputs = {}
    saved_ma_masks = {}
    ma_map = getattr(holder, "_ltss_monthly_age_explicit", None)
    for inp_p in in_periods:
        if any(
            inp_p.start <= kp.stop and kp.start <= inp_p.stop
            for kp in known_periods_to_delete
        ):
            # Only snapshot inputs physically stored on `branch_name` so we
            # never copy an inherited parent input onto a child branch, and
            # always restore a child branch's own explicit override even when
            # the parent also has an input for the same period (Batch 4 R76 P2 #2).
            arr = holder._get_array_from_storage(inp_p, branch_name)
            if arr is not None:
                saved_inputs[inp_p] = arr.copy()
                if isinstance(ma_map, dict) and (branch_name, inp_p) in ma_map:
                    saved_ma_masks[inp_p] = np.asarray(
                        ma_map[(branch_name, inp_p)], dtype=bool
                    ).copy()
    for kp in known_periods_to_delete:
        holder.delete_arrays(kp, branch_name=branch_name)
    if saved_inputs:
        raw_set = _ORIG_HOLDER_SET_INPUT or Holder.set_input
        token = _IN_SYNC.set(True)
        try:
            for inp_p, arr_copy in saved_inputs.items():
                if holder._get_array_from_storage(inp_p, branch_name) is None:
                    raw_set(holder, inp_p, arr_copy, branch_name=branch_name)
                if inp_p in saved_ma_masks:
                    ma_dst = getattr(holder, "_ltss_monthly_age_explicit", None)
                    if not isinstance(ma_dst, dict):
                        ma_dst = {}
                        holder._ltss_monthly_age_explicit = ma_dst
                    ma_dst[(branch_name, inp_p)] = saved_ma_masks[inp_p].copy()
        finally:
            _IN_SYNC.reset(token)


def ltss_monthly_age_explicit_mask(sim, holder, period):
    """Return bool mask of rows with explicit ``monthly_age`` input for ``period``, or None."""
    if sim is None or holder is None:
        return None
    bn = getattr(sim, "branch_name", "default")
    in_ps = set(holder.get_input_periods(branch_name=bn))
    if not in_ps:
        return None
    target_p = period if period in in_ps else None
    if target_p is None:
        prior = [p for p in in_ps if p.stop <= period.stop]
        if not prior:
            return None
        target_p = max(prior, key=lambda p: (p.start, p.stop))
    # Replaying a padded monthly_age array temporarily marks every row.
    # The saved input marker reflects which people actually entered an age.
    marker = "medicaid_ltss_monthly_age_explicit_marker"
    if marker in sim.tax_benefit_system.variables:
        mask = sim._get_recorded_input_array(marker, target_p)
        if mask is not None:
            return np.asarray(mask, dtype=bool)
    ma_map = getattr(holder, "_ltss_monthly_age_explicit", None)
    if isinstance(ma_map, dict) and ma_map:
        cur = sim
        seen = set()
        while cur is not None:
            cur_bn = getattr(cur, "branch_name", "default")
            if cur_bn not in seen:
                seen.add(cur_bn)
                mask = ma_map.get((cur_bn, target_p))
                if mask is not None:
                    return np.asarray(mask, dtype=bool)
            cur = getattr(cur, "parent_branch", None)
    # Batch 4 R78 P2 #4: Fall back to Core-persisted marker holder so native
    # dump_simulation/restore_simulation (even when imported before
    # policyengine_us or without any sidecar file) preserves row-level
    # monthly_age provenance.
    mk_h = (
        sim.get_holder("medicaid_ltss_monthly_age_explicit_marker")
        if "medicaid_ltss_monthly_age_explicit_marker"
        in getattr(sim.tax_benefit_system, "variables", {})
        else None
    )
    if mk_h is not None:
        cur = sim
        seen = set()
        while cur is not None:
            cur_bn = getattr(cur, "branch_name", "default")
            if cur_bn not in seen:
                seen.add(cur_bn)
                mk_arr = mk_h.get_array(target_p, branch_name=cur_bn)
                if mk_arr is not None:
                    return np.asarray(mk_arr, dtype=bool)
            cur = getattr(cur, "parent_branch", None)
    return None


def monthly_age_entered_in_month(person, period):
    """Return a bool mask of people with a ``monthly_age`` entered for ``period``.

    Core carries the marker of who entered an age into later months, where
    ``monthly_age`` itself falls back to the yearly age. This ignores the
    carried value.
    """
    marker = "medicaid_ltss_monthly_age_explicit_marker"
    # Read the marker in every case, so Core records the dependency.
    entered = person(marker, period)
    simulation = person.simulation
    entered_periods = simulation.get_holder(marker).get_input_periods(
        branch_name=simulation.branch_name
    )
    if period in entered_periods:
        return entered
    return np.zeros_like(entered)


def ltss_formula_returned_none(sim, holder, period) -> bool:
    """Return True if a reformed LTSS variable formula ran for ``period`` and returned None."""
    if sim is None or holder is None:
        return False
    bn = getattr(sim, "branch_name", "default")
    if period in holder.get_input_periods(branch_name=bn):
        return False
    none_state = getattr(holder, "_ltss_formula_none_state", None)
    if isinstance(none_state, dict) and none_state:
        cur = sim
        seen = set()
        while cur is not None:
            cur_bn = getattr(cur, "branch_name", "default")
            if cur_bn not in seen:
                seen.add(cur_bn)
                if (cur_bn, period) in none_state:
                    return bool(none_state[(cur_bn, period)])
            cur = getattr(cur, "parent_branch", None)
    # Restored or directly-populated derived cache fallback: if period is a
    # derived cached value without an in-memory _run_formula record, probe the
    # active formula once and cache whether it returns None.
    try:
        if period in holder.get_known_periods(branch_name=bn):
            var = getattr(holder, "variable", None)
            fn = var.get_formula(period) if var is not None else None
            if fn is not None:
                # Batch 4 R76 P2 #3: Honor Core's `defined_for` gate BEFORE
                # invoking `fn` — when every row is masked out by `defined_for`,
                # Core skips running `fn` completely (and we must never invoke
                # a potentially mutating formula on an all-false mask).
                df_spec = getattr(var, "defined_for", None)
                if df_spec is not None:
                    df_name = (
                        df_spec
                        if isinstance(df_spec, str)
                        else getattr(df_spec, "name", None)
                    )
                    if df_name is not None:
                        df_raw = sim.calculate(df_name, period, map_to=var.entity.key)
                        df_arr = np.asarray(df_raw)
                        df_active = (
                            (df_arr > 0)
                            if df_arr.dtype.kind in "iuf"
                            else df_arr.astype(bool)
                        )
                        if not np.any(df_active):
                            ns_map = getattr(holder, "_ltss_formula_none_state", None)
                            if not isinstance(ns_map, dict):
                                ns_map = {}
                                holder._ltss_formula_none_state = ns_map
                            ns_map[(bn, period)] = False
                            return False
                import inspect

                n_args = len(inspect.signature(fn).parameters)
                pop = getattr(holder, "population", None)
                if pop is not None:
                    params = sim.tax_benefit_system.parameters
                    probe_res = (
                        fn(pop, period) if n_args == 2 else fn(pop, period, params)
                    )
                    is_none = probe_res is None
                    ns_map = getattr(holder, "_ltss_formula_none_state", None)
                    if not isinstance(ns_map, dict):
                        ns_map = {}
                        holder._ltss_formula_none_state = ns_map
                    ns_map[(bn, period)] = is_none
                    return is_none
    except Exception:
        pass
    return False


LTSS_PRECISION_PAIRS = (
    (
        "medicaid_ltss_home_market_value",
        "medicaid_ltss_home_market_value_precision_residual",
    ),
    (
        "medicaid_ltss_home_encumbrances",
        "medicaid_ltss_home_encumbrances_precision_residual",
    ),
    (
        "medicaid_ltss_individual_countable_resources",
        "medicaid_ltss_individual_countable_resources_precision_residual",
    ),
    (
        "medicaid_ltss_countable_resources",
        "medicaid_ltss_countable_resources_precision_residual",
    ),
    (
        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
        "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
    ),
    (
        "medicaid_ltss_community_spouse_countable_resources",
        "medicaid_ltss_community_spouse_countable_resources_precision_residual",
    ),
    (
        "medicaid_ltss_csra_resources_awaiting_transfer",
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual",
    ),
    (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
    ),
    (
        "nm_medicaid_ltss_prior_csra_award",
        "nm_medicaid_ltss_prior_csra_award_precision_residual",
    ),
    (
        "tn_medicaid_ltss_declined_csrma",
        "tn_medicaid_ltss_declined_csrma_precision_residual",
    ),
    (
        "medicaid_ltss_csra",
        "medicaid_ltss_csra_precision_residual",
    ),
)
LTSS_PRECISION_MAP = dict(LTSS_PRECISION_PAIRS)
LTSS_DERIVED_PRECISION_KEYS = frozenset(
    (
        "medicaid_ltss_countable_resources",
        "medicaid_ltss_community_spouse_countable_resources",
    )
)
LTSS_EXPLICIT_MARKER_PAIRS = (
    (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker",
    ),
    (
        "nm_medicaid_ltss_prior_csra_award",
        "nm_medicaid_ltss_prior_csra_award_explicit_marker",
    ),
)
LTSS_EXPLICIT_MARKER_MAP = dict(LTSS_EXPLICIT_MARKER_PAIRS)

_INIT_VAR = "medicaid_ltss_is_initial_eligibility_determination"
_INIT_MARKER_VAR = "nm_medicaid_ltss_explicit_initial_determination"
_IN_BUILDER_LOAD = ContextVar("ltss_in_builder_load", default=False)
_IN_SYNC = ContextVar("ltss_in_sync", default=False)


def _ltss_enabled(sim):
    tbs = getattr(sim, "tax_benefit_system", None)
    return bool(getattr(tbs, "_ltss_input_sync", False))


def _eval_numeric_value(value):
    if isinstance(value, str):
        from policyengine_core.tools import eval_expression

        return eval_expression(value)
    if isinstance(value, (list, tuple)) and any(isinstance(x, str) for x in value):
        from policyengine_core.tools import eval_expression

        return [eval_expression(x) if isinstance(x, str) else x for x in value]
    if isinstance(value, np.ndarray) and value.dtype.kind in "OSU":
        from policyengine_core.tools import eval_expression

        return np.array(
            [eval_expression(x) if isinstance(x, str) else x for x in value.flat],
            dtype=np.float64,
        ).reshape(value.shape)
    return value


def _compute_residual_f32(value):
    if isinstance(value, np.ndarray) and value.dtype == np.float32:
        return np.zeros_like(value, dtype=np.float32)
    value = _eval_numeric_value(value)
    arr64 = np.asarray(value, dtype=np.float64)
    return np.where(
        np.isfinite(arr64),
        arr64 - arr64.astype(np.float32).astype(np.float64),
        0.0,
    ).astype(np.float32)


def _monthly_age_inputs(values, default_period):
    """Allocate totals before Core pads missing rows in a shared month."""
    if not isinstance(values, dict):
        if values is None or default_period is None:
            return values
        values = {default_period: values}
    ages = {}
    totals = {}
    for key, value in values.items():
        if value is None:
            continue
        period = pe_periods.period(str(key))
        if period.unit == pe_periods.DAY and period.size == 1 and period.start.day == 1:
            period = period.first_month
        if period.unit == pe_periods.YEAR or (
            period.unit == pe_periods.MONTH and period.size > 1
        ):
            totals[period] = value
        else:
            ages[str(period)] = value

    # As in Core's set_input_divide_by_period, subtract this person's
    # shorter inputs first, then divide the balance over their other months.
    for period in sorted(
        totals, key=lambda p: (p.stop.date - p.start.date, p.start.date)
    ):
        remaining = _eval_numeric_value(totals[period])
        missing = []
        for month in period.get_subperiods(pe_periods.MONTH):
            key = str(month)
            if key in ages:
                remaining -= _eval_numeric_value(ages[key])
            else:
                missing.append(key)
        if missing:
            ages.update(dict.fromkeys(missing, remaining / len(missing)))
        elif not math.isclose(remaining, 0.0, rel_tol=1e-9, abs_tol=1e-6):
            raise ValueError(f"Monthly ages do not add up to the total for {period}")
    return ages


def install_ltss_input_sync():
    """Install Core hooks so flat dicts, axes, and plain Core branches stay synced."""
    if getattr(Holder.set_input, "_syncs_ltss_inputs", False):
        return

    global _ORIG_HOLDER_SET_INPUT
    orig_holder_set_input = Holder.set_input
    _ORIG_HOLDER_SET_INPUT = orig_holder_set_input

    def _delete_non_input_preserving_inputs(
        h, known_periods_to_delete, in_periods, b_name
    ):
        delete_non_input_periods_preserving_inputs(
            h, known_periods_to_delete, in_periods, branch_name=b_name
        )

    def _init_write_is_unchanged(sim_obj, holder, p_obj, array, b_name):
        try:
            if p_obj not in set(holder.get_input_periods(branch_name=b_name)):
                return False
            prev_arr = holder.get_array(p_obj, branch_name=b_name)
            if prev_arr is None:
                return False
            new_bool = np.broadcast_to(np.asarray(array, dtype=bool), prev_arr.shape)
            if not np.array_equal(np.asarray(prev_arr, dtype=bool), new_bool):
                return False
            marker_holder = sim_obj.get_holder(_INIT_MARKER_VAR)
            if marker_holder is None:
                return False
            if p_obj not in set(marker_holder.get_input_periods(branch_name=b_name)):
                return False
            prev_m = marker_holder.get_array(p_obj, branch_name=b_name)
            if prev_m is None:
                return False
            n_people = sim_obj.populations["person"].count
            expected_m = np.broadcast_to(
                np.where(np.asarray(array, dtype=bool), 1, -1).astype(np.int32),
                (n_people,),
            )
            return bool(np.array_equal(np.asarray(prev_m, dtype=np.int32), expected_m))
        except Exception:
            return False

    def _invalidate_init_dependents(sim_obj, p_obj, b_name):
        if getattr(sim_obj, "parent_branch", None) is not None:
            sim_obj._drop_values_that_may_depend_on(_INIT_VAR, p_obj)
            sim_obj._drop_values_that_may_depend_on(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                p_obj,
            )
            scan_bns = {b_name, getattr(sim_obj, "branch_name", "default")}
            has_warmed_ltss = False
            for dep_var in (
                "medicaid_ltss_csra",
                "medicaid_ltss_csra_resource_eligible",
                "medicaid_ltss_home_equity_eligible",
                "is_medicaid_ltss_financial_threshold_eligible",
            ):
                try:
                    dep_h = sim_obj.get_holder(dep_var)
                    if dep_h is not None:
                        for scan_bn in scan_bns:
                            in_ps = set(dep_h.get_input_periods(branch_name=scan_bn))
                            if any(
                                kp not in in_ps
                                for kp in dep_h.get_known_periods(branch_name=scan_bn)
                            ):
                                has_warmed_ltss = True
                                break
                        if has_warmed_ltss:
                            break
                except Exception:
                    pass
            if has_warmed_ltss:
                drop_fn = getattr(sim_obj, "_drop_computed", None)
                if callable(drop_fn):
                    drop_fn(0)
                else:
                    drop_all = getattr(sim_obj, "drop_computed_arrays", None)
                    if callable(drop_all):
                        drop_all()
            return
        for self_var in (_INIT_VAR, _INIT_MARKER_VAR):
            try:
                sh = sim_obj.get_holder(self_var)
                if sh is not None:
                    s_in = set(sh.get_input_periods(branch_name=b_name))
                    to_del = [
                        kp
                        for kp in list(sh.get_known_periods(branch_name=b_name))
                        if kp not in s_in and kp.start > p_obj.start
                    ]
                    _delete_non_input_preserving_inputs(sh, to_del, s_in, b_name)
                    fc_i = getattr(sim_obj, "_fast_cache", None)
                    if isinstance(fc_i, dict):
                        for k in [
                            ck
                            for ck in fc_i
                            if isinstance(ck, tuple)
                            and len(ck) >= 2
                            and ck[0] == self_var
                            and ck[1] not in s_in
                            and ck[1].start > p_obj.start
                        ]:
                            fc_i.pop(k, None)
            except Exception:
                pass
        for dep_var in (
            "medicaid_ltss_csra",
            "medicaid_ltss_csra_resource_eligible",
            "medicaid_ltss_home_equity_eligible",
            "is_medicaid_ltss_financial_threshold_eligible",
        ):
            try:
                dep_h = sim_obj.get_holder(dep_var)
                if dep_h is not None:
                    in_periods = set(dep_h.get_input_periods(branch_name=b_name))
                    to_del = [
                        known_p
                        for known_p in list(dep_h.get_known_periods(branch_name=b_name))
                        if known_p not in in_periods
                    ]
                    _delete_non_input_preserving_inputs(
                        dep_h, to_del, in_periods, b_name
                    )
                    fc = getattr(sim_obj, "_fast_cache", None)
                    if isinstance(fc, dict):
                        for k in [
                            ck
                            for ck in fc
                            if isinstance(ck, tuple)
                            and len(ck) >= 2
                            and ck[0] == dep_var
                            and ck[1] not in in_periods
                        ]:
                            fc.pop(k, None)
            except Exception:
                pass

    @wraps(orig_holder_set_input)
    def synced_holder_set_input(holder, period, array, branch_name="default"):
        sim = getattr(holder, "simulation", None)
        init_unchanged = False
        orig_arg = array
        if (
            not _IN_SYNC.get()
            and not _IN_BUILDER_LOAD.get()
            and sim is not None
            and _ltss_enabled(sim)
            and holder.variable.name == _INIT_VAR
        ):
            p_chk = pe_periods.period(period)
            init_unchanged = _init_write_is_unchanged(
                sim, holder, p_chk, array, branch_name
            )
            if init_unchanged:
                prev_arr = holder.get_array(p_chk, branch_name=branch_name)
                if prev_arr is not None:
                    orig_arg = np.broadcast_to(
                        np.asarray(array, dtype=prev_arr.dtype), prev_arr.shape
                    ).copy()
        result = orig_holder_set_input(holder, period, orig_arg, branch_name)
        if (
            init_unchanged
            or _IN_SYNC.get()
            or getattr(holder.variable, "is_neutralized", False)
        ):
            return result
        if sim is None or not _ltss_enabled(sim):
            return result
        var_name = holder.variable.name
        in_builder = _IN_BUILDER_LOAD.get()
        token = _IN_SYNC.set(True)
        try:
            p_obj = pe_periods.period(period)
            if var_name == "monthly_age" and not in_builder:
                try:
                    ma_mask = np.ones(holder.population.count, dtype=bool)
                    ma_map = getattr(holder, "_ltss_monthly_age_explicit", None)
                    if not isinstance(ma_map, dict):
                        ma_map = {}
                        holder._ltss_monthly_age_explicit = ma_map
                    ma_map[(branch_name, p_obj)] = ma_mask
                    ma_mk_h = sim.get_holder(
                        "medicaid_ltss_monthly_age_explicit_marker"
                    )
                    if ma_mk_h is not None:
                        orig_holder_set_input(ma_mk_h, p_obj, ma_mask, branch_name)
                except Exception:
                    pass
            if var_name in LTSS_PRECISION_MAP:
                # During build_from_entities / restore_simulation, precision
                # residuals were already populated by preprocess_situation or
                # expand_axes (and restored dumps carry their own residuals).
                if not in_builder:
                    res_var = LTSS_PRECISION_MAP[var_name]
                    try:
                        res_holder = sim.get_holder(res_var)
                        if res_holder is not None:
                            lo = _compute_residual_f32(array)
                            orig_holder_set_input(res_holder, p_obj, lo, branch_name)
                    except Exception:
                        pass
            if var_name in LTSS_EXPLICIT_MARKER_MAP and (
                not in_builder or branch_name != "default"
            ):
                marker_var = LTSS_EXPLICIT_MARKER_MAP[var_name]
                try:
                    m_holder = sim.get_holder(marker_var)
                    if m_holder is not None:
                        n_people = sim.populations["person"].count
                        orig_holder_set_input(
                            m_holder,
                            p_obj,
                            np.ones(n_people, dtype=bool),
                            branch_name,
                        )
                except Exception:
                    pass
            if var_name == _INIT_VAR and (not in_builder or branch_name != "default"):
                try:
                    rec = getattr(holder, "_ltss_set_inputs", None)
                    holder._ltss_set_inputs = (
                        frozenset(rec) if rec is not None else frozenset()
                    ) | {(branch_name, p_obj)}
                except Exception:
                    pass
                try:
                    marker_holder = sim.get_holder(_INIT_MARKER_VAR)
                    if marker_holder is not None:
                        n_people = sim.populations["person"].count
                        marker_vals = np.broadcast_to(
                            np.where(np.asarray(array, dtype=bool), 1, -1).astype(
                                np.int32
                            ),
                            (n_people,),
                        ).copy()
                        orig_holder_set_input(
                            marker_holder, p_obj, marker_vals, branch_name
                        )
                except Exception:
                    pass
                if not in_builder:
                    _invalidate_init_dependents(sim, p_obj, branch_name)
            elif "1989" in var_name and (not in_builder or branch_name != "default"):
                try:
                    rec_pre = getattr(holder, "_ltss_set_inputs", None)
                    holder._ltss_set_inputs = (
                        frozenset(rec_pre) if rec_pre is not None else frozenset()
                    ) | {(branch_name, p_obj)}
                except Exception:
                    pass
                if not in_builder:
                    _invalidate_init_dependents(sim, p_obj, branch_name)
            elif (
                var_name
                == "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            ):
                b_map_in = getattr(holder, "_ltss_bound_exact64", None)
                if isinstance(b_map_in, dict):
                    b_map_in.pop(p_obj, None)
                if not in_builder:
                    _invalidate_init_dependents(sim, p_obj, branch_name)
        finally:
            _IN_SYNC.reset(token)
        return result

    synced_holder_set_input._syncs_ltss_inputs = True
    Holder.set_input = synced_holder_set_input

    orig_core_set_input = CoreSimulation.set_input

    @wraps(orig_core_set_input)
    def synced_core_set_input(self, variable_name, period, value):
        init_unchanged = False
        orig_val = value
        if (
            not _IN_SYNC.get()
            and not _IN_BUILDER_LOAD.get()
            and _ltss_enabled(self)
            and variable_name == _INIT_VAR
        ):
            p_chk = pe_periods.period(period)
            h_chk = self.get_holder(_INIT_VAR)
            if h_chk is not None:
                init_unchanged = _init_write_is_unchanged(
                    self, h_chk, p_chk, value, self.branch_name
                )
                if init_unchanged:
                    prev_arr = h_chk.get_array(p_chk, branch_name=self.branch_name)
                    if prev_arr is not None:
                        orig_val = np.broadcast_to(
                            np.asarray(value, dtype=prev_arr.dtype), prev_arr.shape
                        ).copy()
        result = orig_core_set_input(self, variable_name, period, orig_val)
        if (
            init_unchanged
            or _IN_SYNC.get()
            or _IN_BUILDER_LOAD.get()
            or not _ltss_enabled(self)
        ):
            return result
        if variable_name in (
            _INIT_VAR,
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        ):
            p_obj = pe_periods.period(period)
            _invalidate_init_dependents(self, p_obj, self.branch_name)
        return result

    CoreSimulation.set_input = synced_core_set_input

    orig_build_from_entities = SimulationBuilder.build_from_entities

    @wraps(orig_build_from_entities)
    def wrapped_build_from_entities(self, tax_benefit_system, input_dict, *args, **kw):
        _load_dict = input_dict
        if isinstance(input_dict, dict) and isinstance(input_dict.get("people"), dict):
            _new_people = None
            for _pid_c, _pd_c in input_dict["people"].items():
                if not isinstance(_pd_c, dict):
                    continue
                _new_pd = None
                for _vk_c, _vv_c in _pd_c.items():
                    if _vk_c == "monthly_age" and getattr(
                        tax_benefit_system, "_ltss_input_sync", False
                    ):
                        if _new_pd is None:
                            _new_pd = dict(_pd_c)
                        _new_pd[_vk_c] = _monthly_age_inputs(_vv_c, self.default_period)
                        continue
                    if "1989" not in str(_vk_c) or not isinstance(_vv_c, dict):
                        continue
                    _needs_norm = False
                    for _pk_c in _vv_c:
                        try:
                            if str(pe_periods.period(_pk_c)) != str(_pk_c):
                                _needs_norm = True
                                break
                        except Exception:
                            pass
                    if _needs_norm:
                        _norm_v = {}
                        for _pk_c, _pv_c in _vv_c.items():
                            if _pv_c is None:
                                continue
                            try:
                                _ck_c = str(pe_periods.period(_pk_c))
                            except Exception:
                                _ck_c = str(_pk_c)
                            _norm_v[_ck_c] = _pv_c
                        if _new_pd is None:
                            _new_pd = dict(_pd_c)
                        _new_pd[_vk_c] = _norm_v
                if _new_pd is not None:
                    if _new_people is None:
                        _new_people = dict(input_dict["people"])
                    _new_people[_pid_c] = _new_pd
            if _new_people is not None:
                _load_dict = dict(input_dict)
                _load_dict["people"] = _new_people
        token = _IN_BUILDER_LOAD.set(True)
        try:
            sim_built = orig_build_from_entities(
                self, tax_benefit_system, _load_dict, *args, **kw
            )
        finally:
            _IN_BUILDER_LOAD.reset(token)
        if isinstance(input_dict, dict) and sim_built is not None:
            _def_p_raw = getattr(self, "default_period", None)
            _def_p_canon = None
            if _def_p_raw is not None:
                try:
                    _def_p_canon = str(pe_periods.period(_def_p_raw))
                except Exception:
                    _def_p_canon = str(_def_p_raw)
                sim_built._ltss_builder_default_period = _def_p_canon
            if isinstance(input_dict.get("people"), dict):
                _pids_b = [str(k) for k in input_dict["people"].keys()]
                _pre_snap_mut = {}
                for _pid_b, _pd_b in input_dict["people"].items():
                    _pm_b = {}
                    if isinstance(_pd_b, dict):
                        for _vk_b, _vv_b in _pd_b.items():
                            if "1989" in str(_vk_b):
                                if isinstance(_vv_b, dict):
                                    _ps_b = set()
                                    for _pk_b, _pv_b in _vv_b.items():
                                        if _pv_b is None:
                                            continue
                                        try:
                                            _ps_b.add(str(pe_periods.period(_pk_b)))
                                        except Exception:
                                            _ps_b.add(str(_pk_b))
                                    _pm_b[_vk_b] = _ps_b
                                elif _vv_b is not None:
                                    _pm_b[_vk_b] = (
                                        {_def_p_canon} if _def_p_canon else True
                                    )
                    _pre_snap_mut[str(_pid_b)] = _pm_b
                _ax_b = input_dict.get("axes")
                _pre_axis_masks = {}
                if isinstance(_ax_b, (list, tuple)) and _pids_b:
                    import operator as _op_ax

                    _n_base_ax = len(_pids_b)
                    _n_tot_ax = (
                        sim_built.populations["person"].count
                        if "person" in getattr(sim_built, "populations", {})
                        else _n_base_ax
                    )
                    for _dim_b in _ax_b:
                        if not isinstance(_dim_b, (list, tuple)):
                            continue
                        for _ax_item in _dim_b:
                            if not isinstance(_ax_item, dict):
                                continue
                            _ax_vn = str(_ax_item.get("name", ""))
                            if "1989" not in _ax_vn:
                                continue
                            _ax_idx_raw = _ax_item.get("index", 0)
                            try:
                                _ax_idx = _op_ax.index(_ax_idx_raw)
                            except TypeError:
                                _ax_idx = 0
                            _ax_p_raw = _ax_item.get("period") or _def_p_canon
                            if _ax_p_raw is not None:
                                try:
                                    _ax_p_s = str(pe_periods.period(_ax_p_raw))
                                except Exception:
                                    _ax_p_s = str(_ax_p_raw)
                            else:
                                _ax_p_s = None
                            _am_k = (_ax_vn, _ax_p_s)
                            _am_arr = _pre_axis_masks.get(_am_k)
                            if _am_arr is None:
                                _am_arr = np.zeros(_n_tot_ax, dtype=bool)
                            _am_arr[_ax_idx::_n_base_ax] = True
                            _pre_axis_masks[_am_k] = _am_arr
                _pre_snap = {
                    _k_p: {
                        _k_v: (frozenset(_v_v) if isinstance(_v_v, set) else _v_v)
                        for _k_v, _v_v in _v_p.items()
                    }
                    for _k_p, _v_p in _pre_snap_mut.items()
                }
                sim_built._ltss_builder_pre1989_snap = (
                    tuple(_pids_b),
                    _pre_snap,
                )
                sim_built._ltss_builder_pre1989_axis_masks = _pre_axis_masks
        try:
            if (
                isinstance(input_dict, dict)
                and sim_built is not None
                and _ltss_enabled(sim_built)
                and "people" in input_dict
                and isinstance(input_dict["people"], dict)
            ):
                people_dict = _load_dict["people"]
                n_base = len(people_dict)
                axes_spec = input_dict.get("axes")
                has_ma_axis = False
                if isinstance(axes_spec, (list, tuple)):
                    for dim in axes_spec:
                        if isinstance(dim, (list, tuple)) and any(
                            isinstance(ax, dict) and ax.get("name") == "monthly_age"
                            for ax in dim
                        ):
                            has_ma_axis = True
                            break
                if n_base > 0 and (
                    has_ma_axis
                    or any(
                        isinstance(pd, dict) and "monthly_age" in pd
                        for pd in people_dict.values()
                    )
                ):
                    ma_h = sim_built.get_holder("monthly_age")
                    if ma_h is not None:
                        n_total = ma_h.population.count
                        rep = (
                            n_total // n_base if n_base and n_total % n_base == 0 else 1
                        )
                        base_masks = {}
                        def_p = getattr(self, "default_period", None)
                        for idx_p, pdata in enumerate(people_dict.values()):
                            if (
                                not isinstance(pdata, dict)
                                or "monthly_age" not in pdata
                            ):
                                continue
                            ma_v = pdata["monthly_age"]
                            if isinstance(ma_v, dict):
                                for pk, pv in ma_v.items():
                                    if pv is None:
                                        continue
                                    po = pe_periods.period(pk)
                                    if po not in base_masks:
                                        base_masks[po] = np.zeros(n_base, dtype=bool)
                                    base_masks[po][idx_p] = True
                            elif ma_v is not None and def_p is not None:
                                po = pe_periods.period(def_p)
                                if po not in base_masks:
                                    base_masks[po] = np.zeros(n_base, dtype=bool)
                                base_masks[po][idx_p] = True
                        bn_built = getattr(sim_built, "branch_name", "default")
                        ma_map = getattr(ma_h, "_ltss_monthly_age_explicit", None)
                        if not isinstance(ma_map, dict):
                            ma_map = {}
                            ma_h._ltss_monthly_age_explicit = ma_map
                        for po, bmask in base_masks.items():
                            ma_map[(bn_built, po)] = (
                                np.tile(bmask, rep) if rep > 1 else bmask.copy()
                            )
                        if has_ma_axis and isinstance(axes_spec, (list, tuple)):
                            import operator as _op_ma

                            for dim in axes_spec:
                                if not isinstance(dim, (list, tuple)):
                                    continue
                                for ax in dim:
                                    if (
                                        isinstance(ax, dict)
                                        and ax.get("name") == "monthly_age"
                                    ):
                                        ap = pe_periods.period(
                                            ax.get("period") or def_p
                                        )
                                        cur_m = ma_map.get((bn_built, ap))
                                        if cur_m is None:
                                            cur_m = np.zeros(n_total, dtype=bool)
                                        else:
                                            cur_m = cur_m.copy()
                                        try:
                                            ax_idx = _op_ma.index(ax.get("index", 0))
                                        except TypeError:
                                            ax_idx = 0
                                        cur_m[ax_idx::n_base] = True
                                        ma_map[(bn_built, ap)] = cur_m
                        ma_mk_h = (
                            sim_built.get_holder(
                                "medicaid_ltss_monthly_age_explicit_marker"
                            )
                            if "medicaid_ltss_monthly_age_explicit_marker"
                            in getattr(sim_built.tax_benefit_system, "variables", {})
                            else None
                        )
                        if ma_mk_h is not None:
                            raw_set_ma = _ORIG_HOLDER_SET_INPUT or Holder.set_input
                            # Core carries one month's record of who entered an
                            # age into later months, so set each month to everyone
                            # who entered one for it or for a longer period.
                            entered = {}
                            for (bn_k, po_k), mask_v in ma_map.items():
                                if bn_k != bn_built:
                                    continue
                                mask = np.asarray(mask_v, dtype=bool)
                                for month in po_k.get_subperiods(pe_periods.MONTH):
                                    entered[month] = mask | entered.get(month, False)
                            tok_ma = _IN_SYNC.set(True)
                            try:
                                for month, mask in entered.items():
                                    raw_set_ma(ma_mk_h, month, mask, bn_built)
                            finally:
                                _IN_SYNC.reset(tok_ma)
        except Exception:
            pass
        return sim_built

    SimulationBuilder.build_from_entities = wrapped_build_from_entities

    orig_dump_simulation = simulation_dumper.dump_simulation

    @wraps(orig_dump_simulation)
    def wrapped_dump_simulation(simulation, directory, *args, **kwargs):
        res = orig_dump_simulation(simulation, directory, *args, **kwargs)
        try:
            if simulation is not None and _ltss_enabled(simulation):
                ma_h = simulation.get_holder("monthly_age")
                bn_d = getattr(simulation, "branch_name", "default")
                if ma_h is not None:
                    in_ps = list(ma_h.get_input_periods(branch_name=bn_d))
                    serialized = {}
                    for ip in in_ps:
                        mask = ltss_monthly_age_explicit_mask(simulation, ma_h, ip)
                        if mask is not None:
                            serialized[str(ip)] = [bool(x) for x in mask]
                    if serialized:
                        import json

                        sd_os = getattr(simulation_dumper, "os", None)
                        sd_open = getattr(simulation_dumper, "open", open)
                        if sd_os is not None:
                            meta_path = sd_os.path.join(
                                directory,
                                "__entities__",
                                "ltss_monthly_age_explicit.json",
                            )
                            with sd_open(meta_path, "w") as mf:
                                mf.write(json.dumps(serialized))
        except Exception:
            pass
        return res

    simulation_dumper.dump_simulation = wrapped_dump_simulation

    orig_restore_simulation = simulation_dumper.restore_simulation

    @wraps(orig_restore_simulation)
    def wrapped_restore_simulation(directory, *args, **kwargs):
        token = _IN_BUILDER_LOAD.set(True)
        try:
            sim_restored = orig_restore_simulation(directory, *args, **kwargs)
        finally:
            _IN_BUILDER_LOAD.reset(token)
        try:
            if sim_restored is not None and _ltss_enabled(sim_restored):
                sd_os = getattr(simulation_dumper, "os", None)
                sd_open = getattr(simulation_dumper, "open", open)
                if sd_os is not None:
                    meta_path = sd_os.path.join(
                        directory,
                        "__entities__",
                        "ltss_monthly_age_explicit.json",
                    )
                    if sd_os.path.exists(meta_path):
                        import json

                        with sd_open(meta_path) as mf:
                            raw_map = json.loads(mf.read())
                        ma_h = sim_restored.get_holder("monthly_age")
                        bn_r = getattr(sim_restored, "branch_name", "default")
                        if ma_h is not None and isinstance(raw_map, dict):
                            ma_map = getattr(ma_h, "_ltss_monthly_age_explicit", None)
                            if not isinstance(ma_map, dict):
                                ma_map = {}
                                ma_h._ltss_monthly_age_explicit = ma_map
                            for pk, mv in raw_map.items():
                                ma_map[(bn_r, pe_periods.period(pk))] = np.asarray(
                                    mv, dtype=bool
                                )
        except Exception:
            pass
        return sim_restored

    simulation_dumper.restore_simulation = wrapped_restore_simulation

    orig_expand_axes = SimulationBuilder.expand_axes

    @wraps(orig_expand_axes)
    def synced_expand_axes(self):
        result = orig_expand_axes(self)
        perpendicular_dimensions = self.axes
        if not perpendicular_dimensions:
            return result
        cell_count = 1
        for parallel_axes in perpendicular_dimensions:
            if not parallel_axes:
                continue
            cell_count *= parallel_axes[0]["count"]
        if len(perpendicular_dimensions) == 1 and len(perpendicular_dimensions[0]):
            parallel_axes = perpendicular_dimensions[0]
            axis_count = parallel_axes[0]["count"]
            axis_entity = self.get_variable_entity(parallel_axes[0]["name"])
            axis_entity_step_size = self.entity_counts[axis_entity.plural]
            explicit_axis_names = {ax.get("name") for ax in parallel_axes}
            for axis in parallel_axes:
                axis_name = axis["name"]
                if axis_name not in LTSS_PRECISION_MAP:
                    continue
                res_name = LTSS_PRECISION_MAP[axis_name]
                if res_name in explicit_axis_names:
                    continue
                try:
                    axis_entity.get_variable(res_name)
                except Exception:
                    continue
                axis_index = axis.get("index", 0)
                axis_period = axis.get("period") or self.default_period
                p_str = str(axis_period)
                res_arr = self.get_input(res_name, p_str)
                if res_arr is None:
                    res_arr = np.zeros(
                        axis_count * axis_entity_step_size, dtype=np.float32
                    )
                elif res_arr.size == axis_entity_step_size:
                    res_arr = np.tile(res_arr, axis_count)
                else:
                    res_arr = res_arr.copy()
                vals64 = np.linspace(
                    float(axis["min"]),
                    float(axis["max"]),
                    num=axis_count,
                    dtype=np.float64,
                )
                lo = _compute_residual_f32(vals64)
                res_arr[axis_index::axis_entity_step_size] = lo
                self.input_buffer[res_name][p_str] = res_arr
                if axis_name in LTSS_EXPLICIT_MARKER_MAP:
                    m_name = LTSS_EXPLICIT_MARKER_MAP[axis_name]
                    if m_name not in explicit_axis_names:
                        try:
                            axis_entity.get_variable(m_name)
                            m_arr = self.get_input(m_name, p_str)
                            if m_arr is None:
                                m_arr = np.zeros(
                                    axis_count * axis_entity_step_size, dtype=bool
                                )
                            elif m_arr.size == axis_entity_step_size:
                                m_arr = np.tile(m_arr, axis_count)
                            else:
                                m_arr = m_arr.copy()
                            m_arr[axis_index::axis_entity_step_size] = True
                            self.input_buffer[m_name][p_str] = m_arr
                        except Exception:
                            pass
        else:
            if not any(
                axis.get("name") in LTSS_PRECISION_MAP
                or axis.get("name") in LTSS_EXPLICIT_MARKER_MAP
                for parallel_axes in perpendicular_dimensions
                for axis in parallel_axes
            ):
                return result
            first_axes_count = [
                parallel_axes[0]["count"] for parallel_axes in perpendicular_dimensions
            ]
            axes_linspaces = [
                np.linspace(0, axis_count - 1, num=axis_count)
                for axis_count in first_axes_count
            ]
            axes_meshes = np.meshgrid(*axes_linspaces)
            for parallel_axes, mesh in zip(perpendicular_dimensions, axes_meshes):
                axis_count = parallel_axes[0]["count"]
                axis_entity = self.get_variable_entity(parallel_axes[0]["name"])
                axis_entity_step_size = self.entity_counts[axis_entity.plural]
                explicit_axis_names = {ax.get("name") for ax in parallel_axes}
                for axis in parallel_axes:
                    axis_name = axis["name"]
                    if axis_name not in LTSS_PRECISION_MAP:
                        continue
                    res_name = LTSS_PRECISION_MAP[axis_name]
                    if res_name in explicit_axis_names:
                        continue
                    try:
                        axis_entity.get_variable(res_name)
                    except Exception:
                        continue
                    axis_index = axis.get("index", 0)
                    axis_period = axis.get("period") or self.default_period
                    p_str = str(axis_period)
                    res_arr = self.get_input(res_name, p_str)
                    if res_arr is None:
                        res_arr = np.zeros(
                            cell_count * axis_entity_step_size, dtype=np.float32
                        )
                    elif res_arr.size == axis_entity_step_size:
                        res_arr = np.tile(res_arr, cell_count)
                    else:
                        res_arr = res_arr.copy()
                    if axis_count == 1:
                        vals64 = np.full(
                            cell_count, float(axis["min"]), dtype=np.float64
                        )
                    else:
                        vals64 = float(axis["min"]) + mesh.reshape(cell_count) * (
                            float(axis["max"]) - float(axis["min"])
                        ) / (axis_count - 1)
                    lo = _compute_residual_f32(vals64)
                    res_arr[axis_index::axis_entity_step_size] = lo
                    self.input_buffer[res_name][p_str] = res_arr
                    if axis_name in LTSS_EXPLICIT_MARKER_MAP:
                        m_name = LTSS_EXPLICIT_MARKER_MAP[axis_name]
                        if m_name not in explicit_axis_names:
                            try:
                                axis_entity.get_variable(m_name)
                                m_arr = self.get_input(m_name, p_str)
                                if m_arr is None:
                                    m_arr = np.zeros(
                                        cell_count * axis_entity_step_size, dtype=bool
                                    )
                                elif m_arr.size == axis_entity_step_size:
                                    m_arr = np.tile(m_arr, cell_count)
                                else:
                                    m_arr = m_arr.copy()
                                m_arr[axis_index::axis_entity_step_size] = True
                                self.input_buffer[m_name][p_str] = m_arr
                            except Exception:
                                pass
        return result

    SimulationBuilder.expand_axes = synced_expand_axes

    _SNAP_VAR_NAME = (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    )
    orig_run_formula = CoreSimulation._run_formula
    if not getattr(orig_run_formula, "_records_ltss_snap_formula", False):

        @wraps(orig_run_formula)
        def run_formula_with_ltss_snap_record(self, variable, population, period):
            var_name = getattr(variable, "name", "")
            is_snap = var_name == _SNAP_VAR_NAME and _ltss_enabled(self)
            pre_seq = getattr(self, "_inputs_set", 0) if is_snap else 0
            pre_drop_gen = getattr(self, "_ltss_drop_gen", 0) if is_snap else 0
            res = orig_run_formula(self, variable, population, period)
            if var_name.startswith(
                (
                    "medicaid_ltss_",
                    "az_medicaid_ltss_",
                    "tn_medicaid_ltss_",
                    "nm_medicaid_ltss_",
                )
            ):
                try:
                    h_ns = population.get_holder(var_name)
                    if h_ns is not None:
                        bn_ns = getattr(self, "branch_name", "default")
                        if variable.get_formula(period) is not None:
                            ns_map = getattr(h_ns, "_ltss_formula_none_state", None)
                            if not isinstance(ns_map, dict):
                                ns_map = {}
                                h_ns._ltss_formula_none_state = ns_map
                            ns_map[(bn_ns, period)] = res is None
                        if (
                            res is None
                            and var_name
                            in (
                                "medicaid_ltss_interest_income",
                                "medicaid_ltss_dividend_income",
                            )
                            and period not in h_ns.get_input_periods(branch_name=bn_ns)
                            and period.this_year
                            not in h_ns.get_input_periods(branch_name=bn_ns)
                        ):
                            st_b4 = population.household("state_code", period)
                            st_vals = st_b4.possible_values
                            is_b4 = (
                                (st_b4 == st_vals.AZ)
                                | (st_b4 == st_vals.TN)
                                | (st_b4 == st_vals.NM)
                            )
                            if np.all(is_b4):
                                return np.zeros(population.count, dtype=np.float32)
                            if np.any(is_b4):
                                if getattr(variable, "uprating", None) is not None:
                                    # Batch 4 R78 P2 #2: Match Core's
                                    # uprating carry-over for non-Batch-4
                                    # rows while preserving month-scoped $0
                                    # for Batch 4 states.
                                    prior_up = [
                                        ip
                                        for ip in h_ns.get_input_periods(
                                            branch_name=bn_ns
                                        )
                                        if ip.unit == variable.definition_period
                                        and ip.start < period.start
                                    ]
                                    if prior_up:
                                        from policyengine_core.simulations.simulation import (
                                            _latest_input_key,
                                            _uprating_index_value,
                                            get_parameter,
                                        )

                                        last_up = max(
                                            prior_up,
                                            key=lambda p: _latest_input_key(
                                                p, variable.definition_period
                                            ),
                                        )
                                        up_param = get_parameter(
                                            self.tax_benefit_system.parameters,
                                            variable.uprating,
                                        )
                                        v_last = _uprating_index_value(
                                            up_param, last_up.start
                                        )
                                        v_cur = _uprating_index_value(
                                            up_param, period.start
                                        )
                                        carried_u = h_ns.get_array(
                                            last_up, branch_name=bn_ns
                                        )
                                        if carried_u is not None:
                                            # Batch 4 R79 P2 #2 & #3: Match Core's
                                            # factor-1 fallback when v_last == 0
                                            # (for non-Batch-4 rows while AZ/TN/NM
                                            # stay month-scoped at $0) AND record
                                            # Core's cross-period derived dependency
                                            # so later prior-period inputs invalidate
                                            # warm cached months.
                                            from policyengine_core.data_storage.store_history import (
                                                next_sequence_number,
                                            )

                                            self._get_store_history().record_derived(
                                                var_name, next_sequence_number()
                                            )
                                            up_factor = (
                                                float(v_cur) / float(v_last)
                                                if v_last
                                                else 1.0
                                            )
                                            uprated_f32 = (
                                                np.broadcast_to(
                                                    np.asarray(
                                                        carried_u, dtype=np.float64
                                                    ),
                                                    (population.count,),
                                                )
                                                * up_factor
                                            ).astype(np.float32)
                                            return np.where(
                                                is_b4,
                                                np.float32(0.0),
                                                uprated_f32,
                                            )
                                elif (
                                    getattr(
                                        self.tax_benefit_system,
                                        "auto_carry_over_input_variables",
                                        True,
                                    )
                                    and getattr(variable, "calculate_output", None)
                                    is None
                                ):
                                    prior_in = [
                                        ip
                                        for ip in h_ns.get_input_periods(
                                            branch_name=bn_ns
                                        )
                                        if ip.start <= period.start
                                    ]
                                    if prior_in:
                                        last_in = max(
                                            prior_in,
                                            key=lambda p: (p.start, p.stop),
                                        )
                                        carried = h_ns.get_array(
                                            last_in, branch_name=bn_ns
                                        )
                                        if carried is not None:
                                            from policyengine_core.data_storage.store_history import (
                                                next_sequence_number,
                                            )

                                            self._get_store_history().record_derived(
                                                var_name, next_sequence_number()
                                            )
                                            carried_f32 = np.broadcast_to(
                                                np.asarray(carried, dtype=np.float32),
                                                (population.count,),
                                            )
                                            return np.where(
                                                is_b4,
                                                np.float32(0.0),
                                                carried_f32,
                                            )
                except Exception:
                    pass
            if is_snap:
                try:
                    post_seq = getattr(self, "_inputs_set", 0)
                    post_drop_gen = getattr(self, "_ltss_drop_gen", 0)
                    if post_seq != pre_seq or post_drop_gen != pre_drop_gen:
                        h_mut = population.get_holder(_SNAP_VAR_NAME)
                        if h_mut is not None:
                            bn_mut = getattr(self, "branch_name", "default")
                            mut_map = getattr(h_mut, "_ltss_mutated_periods", None)
                            if not isinstance(mut_map, dict):
                                mut_map = {}
                                h_mut._ltss_mutated_periods = mut_map
                            pend_map = getattr(h_mut, "_ltss_pending_mut_snap", None)
                            if not isinstance(pend_map, dict):
                                pend_map = {}
                                h_mut._ltss_pending_mut_snap = pend_map
                            snap_fn_mut = variable.get_formula(period)
                            pend_map[(bn_mut, period)] = id(snap_fn_mut)
                            if res is None:
                                cast32_mut = None
                            else:
                                cast32_mut = np.broadcast_to(
                                    np.asarray(res, dtype=np.float32),
                                    (population.count,),
                                ).copy()
                                if getattr(variable, "defined_for", None) is not None:
                                    try:
                                        df_mask_m = (
                                            np.asarray(
                                                self.calculate(
                                                    variable.defined_for,
                                                    period,
                                                    map_to=variable.entity.key,
                                                )
                                            )
                                            > 0
                                        )
                                        cast32_mut = np.where(
                                            df_mask_m,
                                            cast32_mut,
                                            np.float32(variable.default_value),
                                        )
                                    except Exception:
                                        pass
                            mut_map[(bn_mut, period)] = (
                                id(snap_fn_mut),
                                cast32_mut,
                            )
                            b_map_mut = getattr(h_mut, "_ltss_bound_exact64", None)
                            if isinstance(b_map_mut, dict):
                                b_map_mut.pop(period, None)
                        return res
                    from policyengine_core.simulations.simulation import _untraced

                    h = population.get_holder(_SNAP_VAR_NAME)
                    if h is not None:
                        if not isinstance(getattr(h, "_ltss_probe_cache", None), dict):
                            h._ltss_probe_cache = {}
                        bn = getattr(self, "branch_name", "default")
                        seq = post_seq
                        drop_gen = post_drop_gen
                        params_at = _untraced(self.tax_benefit_system.parameters)(
                            period
                        )
                        wrote_in = period in h.get_input_periods(branch_name=bn)
                        snap_fn_cur = variable.get_formula(period)
                        cache_key = (
                            id(self),
                            bn,
                            period,
                            seq,
                            drop_gen,
                            id(variable),
                            id(snap_fn_cur),
                        )
                        if res is None:
                            h._ltss_probe_cache[cache_key] = (
                                True,
                                None,
                                wrote_in,
                                None,
                                params_at,
                            )
                        else:
                            res_arr = np.asarray(res)
                            exact64 = np.broadcast_to(
                                res_arr.astype(np.float64), (population.count,)
                            ).copy()
                            cast32 = np.broadcast_to(
                                res_arr.astype(np.float32), (population.count,)
                            ).copy()
                            if getattr(variable, "defined_for", None) is not None:
                                try:
                                    df_mask = (
                                        np.asarray(
                                            self.calculate(
                                                variable.defined_for,
                                                period,
                                                map_to=variable.entity.key,
                                            )
                                        )
                                        > 0
                                    )
                                    exact64 = np.where(
                                        df_mask, exact64, float(variable.default_value)
                                    )
                                    cast32 = np.where(
                                        df_mask,
                                        cast32,
                                        np.float32(variable.default_value),
                                    )
                                except Exception:
                                    pass
                            bl_vars = getattr(
                                self.tax_benefit_system, "cache_blacklist", None
                            )
                            is_uncached = bool(getattr(h, "_do_not_store", False)) or (
                                bool(getattr(self, "opt_out_cache", False))
                                and bool(bl_vars)
                                and variable.name in bl_vars
                            )
                            stored_c32 = None if is_uncached else cast32
                            h._ltss_probe_cache[cache_key] = (
                                False,
                                exact64,
                                wrote_in,
                                stored_c32,
                                params_at,
                            )
                            if not is_uncached and not wrote_in:
                                b_map = getattr(h, "_ltss_bound_exact64", None)
                                if not isinstance(b_map, dict):
                                    b_map = {}
                                    h._ltss_bound_exact64 = b_map
                                b_map[period] = (
                                    False,
                                    exact64.copy(),
                                    cast32.copy(),
                                    id(snap_fn_cur),
                                )
                except Exception:
                    pass
            return res

        run_formula_with_ltss_snap_record._records_ltss_snap_formula = True
        CoreSimulation._run_formula = run_formula_with_ltss_snap_record

    def _prune_ltss_bound_after_drop(holder, since, branch_name=None, sim=None):
        bn = (
            branch_name
            if branch_name is not None
            else getattr(getattr(holder, "simulation", None), "branch_name", "default")
        )
        known = set(holder.get_known_periods(branch_name=bn))
        mut_map = getattr(holder, "_ltss_mutated_periods", None)
        if isinstance(mut_map, dict) and mut_map:
            if since is None:
                mut_map.clear()
            else:
                for mk in list(mut_map.keys()):
                    if mk[0] == bn and mk[1] not in known:
                        mut_map.pop(mk, None)
        ns_map = getattr(holder, "_ltss_formula_none_state", None)
        if isinstance(ns_map, dict) and ns_map:
            if since is None:
                ns_map.clear()
            else:
                for nk in list(ns_map.keys()):
                    if nk[0] == bn and nk[1] not in known:
                        ns_map.pop(nk, None)
        b_map = getattr(holder, "_ltss_bound_exact64", None)
        if not isinstance(b_map, dict) or not b_map:
            return
        seq_map = getattr(holder, "_ltss_bound_seq", None)
        if since is None:
            b_map.clear()
            if isinstance(seq_map, dict):
                seq_map.clear()
            return
        in_periods = set(holder.get_input_periods(branch_name=bn))
        allowed_hist_ids = set()
        _cur_s = sim
        while _cur_s is not None:
            _sh_cur = getattr(_cur_s, "_store_history", None)
            if _sh_cur is not None:
                allowed_hist_ids.add(id(_sh_cur))
            _cur_s = getattr(_cur_s, "parent_branch", None)
        for kp in list(b_map.keys()):
            vp = b_map[kp]
            if kp in in_periods:
                # Core's selective _drop_computed(since=...) never drops an
                # input period from a holder, so a sparse snapshot's omitted
                # rows can become stale even when cur_arr is unchanged. Drop
                # unless we have proof from the same (or ancestor) StoreHistory
                # that the probe finished strictly before `since`.
                b_info = seq_map.get(kp) if isinstance(seq_map, dict) else None
                if not (
                    isinstance(b_info, tuple)
                    and len(b_info) == 2
                    and b_info[0] in allowed_hist_ids
                    and isinstance(b_info[1], int)
                    and isinstance(since, int)
                    and since > b_info[1]
                ):
                    b_map.pop(kp, None)
                    if isinstance(seq_map, dict):
                        seq_map.pop(kp, None)
                    continue
            if isinstance(vp, tuple) and len(vp) == 4:
                if (
                    vp[0]  # b_was_none: drop unconditionally
                    or vp[1] is None  # b_exact64
                    or vp[2] is None  # b_f32
                    or kp not in known
                ):
                    b_map.pop(kp, None)
                    if isinstance(seq_map, dict):
                        seq_map.pop(kp, None)
                    continue
                ref_f32 = vp[2]
            elif isinstance(vp, tuple) and len(vp) == 2:
                if vp[0] is None or vp[1] is None or kp not in known:
                    b_map.pop(kp, None)
                    if isinstance(seq_map, dict):
                        seq_map.pop(kp, None)
                    continue
                ref_f32 = vp[0]
            else:
                b_map.pop(kp, None)
                if isinstance(seq_map, dict):
                    seq_map.pop(kp, None)
                continue
            cur_arr = holder.get_array(kp, branch_name=bn)
            if cur_arr is None or not np.array_equal(
                np.asarray(cur_arr, dtype=np.float32),
                np.asarray(ref_f32, dtype=np.float32),
                equal_nan=True,
            ):
                b_map.pop(kp, None)
                if isinstance(seq_map, dict):
                    seq_map.pop(kp, None)

    def _evict_ltss_on_delete(holder, period=None, branch_name="default"):
        def _period_matches(kp, period_arg, p_obj_arg):
            if kp == period_arg or (p_obj_arg is not None and kp == p_obj_arg):
                return True
            if p_obj_arg is not None:
                try:
                    kp_obj = pe_periods.period(kp)
                    if (
                        kp_obj.start <= p_obj_arg.stop
                        and kp_obj.stop >= p_obj_arg.start
                    ):
                        return True
                except Exception:
                    pass
            return False

        p_obj = None
        if period is not None:
            try:
                p_obj = pe_periods.period(period)
            except Exception:
                p_obj = None
        b_map = getattr(holder, "_ltss_bound_exact64", None)
        seq_map = getattr(holder, "_ltss_bound_seq", None)
        if isinstance(b_map, dict) and b_map:
            if period is None:
                b_map.clear()
                if isinstance(seq_map, dict):
                    seq_map.clear()
            else:
                for kp in list(b_map.keys()):
                    if _period_matches(kp, period, p_obj):
                        b_map.pop(kp, None)
                        if isinstance(seq_map, dict):
                            seq_map.pop(kp, None)
        pc = getattr(holder, "_ltss_probe_cache", None)
        if isinstance(pc, dict) and pc:
            if period is None:
                pc.clear()
            else:
                for k in list(pc.keys()):
                    if not (isinstance(k, tuple) and len(k) >= 3) or _period_matches(
                        k[2], period, p_obj
                    ):
                        pc.pop(k, None)
        ec = getattr(holder, "_ltss_exact64_cache", None)
        if isinstance(ec, dict) and ec:
            if period is None:
                ec.clear()
            else:
                for k in list(ec.keys()):
                    if not (isinstance(k, tuple) and len(k) >= 3) or _period_matches(
                        k[2], period, p_obj
                    ):
                        ec.pop(k, None)
        mm = getattr(holder, "_ltss_mutated_periods", None)
        if isinstance(mm, dict) and mm:
            if period is None:
                for k in [k for k in mm if k[0] == branch_name]:
                    mm.pop(k, None)
            else:
                for k in list(mm.keys()):
                    if k[0] == branch_name and _period_matches(k[1], period, p_obj):
                        mm.pop(k, None)
        ns = getattr(holder, "_ltss_formula_none_state", None)
        if isinstance(ns, dict) and ns:
            if period is None:
                for k in [k for k in ns if k[0] == branch_name]:
                    ns.pop(k, None)
            else:
                for k in list(ns.keys()):
                    if k[0] == branch_name and _period_matches(k[1], period, p_obj):
                        ns.pop(k, None)
        ma_m = getattr(holder, "_ltss_monthly_age_explicit", None)
        if isinstance(ma_m, dict) and ma_m:
            if period is None:
                for k in [k for k in ma_m if k[0] == branch_name]:
                    ma_m.pop(k, None)
            else:
                for k in list(ma_m.keys()):
                    if k[0] == branch_name and _period_matches(k[1], period, p_obj):
                        ma_m.pop(k, None)

    orig_drop_computed = getattr(CoreSimulation, "_drop_computed", None)
    if callable(orig_drop_computed) and not getattr(
        orig_drop_computed, "_bumps_ltss_drop_gen", False
    ):

        @wraps(orig_drop_computed)
        def drop_computed_with_ltss_gen(self, *args, **kwargs):
            since = args[0] if args else kwargs.get("since")
            res = orig_drop_computed(self, *args, **kwargs)
            self._ltss_drop_gen = getattr(self, "_ltss_drop_gen", 0) + 1
            try:
                sim_id = id(self)
                h = self.get_holder(_SNAP_VAR_NAME)
                pc = getattr(h, "_ltss_probe_cache", None) if h is not None else None
                if isinstance(pc, dict):
                    for k in [k for k in pc if k[0] == sim_id]:
                        pc.pop(k, None)
                if h is not None:
                    _prune_ltss_bound_after_drop(
                        h,
                        since,
                        branch_name=getattr(self, "branch_name", "default"),
                        sim=self,
                    )
            except Exception:
                pass
            return res

        drop_computed_with_ltss_gen._bumps_ltss_drop_gen = True
        CoreSimulation._drop_computed = drop_computed_with_ltss_gen

    orig_drop_arrays = getattr(CoreSimulation, "drop_computed_arrays", None)
    if callable(orig_drop_arrays) and not getattr(
        orig_drop_arrays, "_bumps_ltss_drop_gen", False
    ):

        @wraps(orig_drop_arrays)
        def drop_arrays_with_ltss_gen(self, *args, **kwargs):
            res = orig_drop_arrays(self, *args, **kwargs)
            self._ltss_drop_gen = getattr(self, "_ltss_drop_gen", 0) + 1
            try:
                sim_id = id(self)
                h = self.get_holder(_SNAP_VAR_NAME)
                pc = getattr(h, "_ltss_probe_cache", None) if h is not None else None
                if isinstance(pc, dict):
                    for k in [k for k in pc if k[0] == sim_id]:
                        pc.pop(k, None)
                bm = getattr(h, "_ltss_bound_exact64", None) if h is not None else None
                if isinstance(bm, dict):
                    bm.clear()
                mm = (
                    getattr(h, "_ltss_mutated_periods", None) if h is not None else None
                )
                if isinstance(mm, dict):
                    mm.clear()
                for pop in getattr(self, "populations", {}).values():
                    for hh in getattr(pop, "_holders", {}).values():
                        ns_h = getattr(hh, "_ltss_formula_none_state", None)
                        if isinstance(ns_h, dict):
                            ns_h.clear()
            except Exception:
                pass
            return res

        drop_arrays_with_ltss_gen._bumps_ltss_drop_gen = True
        CoreSimulation.drop_computed_arrays = drop_arrays_with_ltss_gen

    orig_sim_clone = getattr(CoreSimulation, "clone", None)
    if callable(orig_sim_clone) and not getattr(
        orig_sim_clone, "_remaps_ltss_bound_seq", False
    ):

        @wraps(orig_sim_clone)
        def clone_sim_with_ltss_bound(self, *args, **kwargs):
            new = orig_sim_clone(self, *args, **kwargs)
            try:
                old_sh = getattr(self, "_store_history", None)
                new_sh = getattr(new, "_store_history", None)
                if old_sh is not None and new_sh is not None and old_sh is not new_sh:
                    old_id = id(old_sh)
                    new_id = id(new_sh)
                    h = new.get_holder(_SNAP_VAR_NAME)
                    seq_map = (
                        getattr(h, "_ltss_bound_seq", None) if h is not None else None
                    )
                    if isinstance(seq_map, dict) and seq_map:
                        for kp, b_info in list(seq_map.items()):
                            if (
                                isinstance(b_info, tuple)
                                and len(b_info) == 2
                                and b_info[0] == old_id
                            ):
                                seq_map[kp] = (new_id, b_info[1])
            except Exception:
                pass
            return new

        clone_sim_with_ltss_bound._remaps_ltss_bound_seq = True
        CoreSimulation.clone = clone_sim_with_ltss_bound

    from policyengine_core.holders import Holder as CoreHolder

    orig_holder_clone = getattr(CoreHolder, "clone", None)
    if callable(orig_holder_clone) and not getattr(
        orig_holder_clone, "_clones_ltss_bound_exact64", False
    ):

        @wraps(orig_holder_clone)
        def clone_holder_with_ltss_bound(self, *args, **kwargs):
            new = orig_holder_clone(self, *args, **kwargs)
            b_map = getattr(self, "_ltss_bound_exact64", None)
            if isinstance(b_map, dict):
                copied_b = {}
                for kp, vp in b_map.items():
                    if isinstance(vp, tuple):
                        copied_b[kp] = tuple(
                            el.copy() if hasattr(el, "copy") else el for el in vp
                        )
                    else:
                        copied_b[kp] = vp
                new._ltss_bound_exact64 = copied_b
            seq_map = getattr(self, "_ltss_bound_seq", None)
            if isinstance(seq_map, dict):
                new._ltss_bound_seq = dict(seq_map)
            pc = getattr(self, "_ltss_probe_cache", None)
            if isinstance(pc, dict):
                new._ltss_probe_cache = dict(pc)
            ec = getattr(self, "_ltss_exact64_cache", None)
            if isinstance(ec, dict):
                new._ltss_exact64_cache = dict(ec)
            mm = getattr(self, "_ltss_mutated_periods", None)
            if isinstance(mm, dict):
                new._ltss_mutated_periods = {
                    mk: (
                        mv[0],
                        mv[1].copy() if hasattr(mv[1], "copy") else mv[1],
                    )
                    for mk, mv in mm.items()
                }
            ns = getattr(self, "_ltss_formula_none_state", None)
            if isinstance(ns, dict):
                new._ltss_formula_none_state = dict(ns)
            ma_m = getattr(self, "_ltss_monthly_age_explicit", None)
            if isinstance(ma_m, dict):
                new._ltss_monthly_age_explicit = {
                    mk: mv.copy() if hasattr(mv, "copy") else mv
                    for mk, mv in ma_m.items()
                }
            return new

        clone_holder_with_ltss_bound._clones_ltss_bound_exact64 = True
        CoreHolder.clone = clone_holder_with_ltss_bound

    orig_holder_put = getattr(CoreHolder, "put_in_cache", None)
    if callable(orig_holder_put) and not getattr(
        orig_holder_put, "_tracks_ltss_mut_snap", False
    ):

        @wraps(orig_holder_put)
        def put_in_cache_with_ltss_mut(self, value, period, *args, **kwargs):
            res = orig_holder_put(self, value, period, *args, **kwargs)
            try:
                bn = args[0] if len(args) >= 1 else kwargs.get("branch_name", "default")
                key = (bn, period)
                pend = getattr(self, "_ltss_pending_mut_snap", None)
                mut_map = getattr(self, "_ltss_mutated_periods", None)
                if isinstance(pend, dict) and key in pend:
                    fn_id = pend.pop(key)
                    if value is not None:
                        if not isinstance(mut_map, dict):
                            mut_map = {}
                            self._ltss_mutated_periods = mut_map
                        mut_map[key] = (
                            fn_id,
                            np.asarray(value, dtype=np.float32).copy(),
                        )
                elif isinstance(mut_map, dict) and key in mut_map:
                    mut_map.pop(key, None)
                ns = getattr(self, "_ltss_formula_none_state", None)
                if (
                    isinstance(ns, dict)
                    and key in ns
                    and period in self.get_input_periods(branch_name=bn)
                ):
                    ns.pop(key, None)
            except Exception:
                pass
            return res

        put_in_cache_with_ltss_mut._tracks_ltss_mut_snap = True
        CoreHolder.put_in_cache = put_in_cache_with_ltss_mut

    orig_holder_drop = getattr(CoreHolder, "_drop_computed", None)
    if callable(orig_holder_drop) and not getattr(
        orig_holder_drop, "_clears_ltss_bound_exact64", False
    ):

        @wraps(orig_holder_drop)
        def drop_holder_with_ltss_bound(self, *args, **kwargs):
            since = args[0] if args else kwargs.get("since")
            res = orig_holder_drop(self, *args, **kwargs)
            _sim = getattr(self, "simulation", None)
            _prune_ltss_bound_after_drop(
                self,
                since,
                branch_name=getattr(_sim, "branch_name", "default"),
                sim=_sim,
            )
            return res

        drop_holder_with_ltss_bound._clears_ltss_bound_exact64 = True
        CoreHolder._drop_computed = drop_holder_with_ltss_bound

    def _invalidate_pre1989_on_delete(holder_obj, period=None, branch_name="default"):
        _vn_del = str(getattr(getattr(holder_obj, "variable", None), "name", ""))
        if "1989" not in _vn_del:
            return
        _sim_del = getattr(holder_obj, "simulation", None)
        if _sim_del is None:
            return
        _fc_del = getattr(_sim_del, "_fast_cache", None)
        _dep_vars_1989 = (
            "medicaid_ltss_csra",
            "medicaid_ltss_csra_resource_eligible",
            "medicaid_ltss_home_equity_eligible",
            "is_medicaid_ltss_financial_threshold_eligible",
        )
        _bns_evict = {branch_name, getattr(_sim_del, "branch_name", "default")}
        for _dv in _dep_vars_1989:
            try:
                _dh = _sim_del.get_holder(_dv)
            except Exception:
                _dh = None
            if _dh is None:
                continue
            try:
                _all_in_ps = set()
                for _bn_e in _bns_evict:
                    _in_ps = set(_dh.get_input_periods(branch_name=_bn_e))
                    _all_in_ps.update(_in_ps)
                    _kn_ps = list(_dh.get_known_periods(branch_name=_bn_e))
                    _to_drop = [kp for kp in _kn_ps if kp not in _in_ps]
                    if _to_drop:
                        _mem = getattr(_dh, "_memory_storage", None)
                        _arrs = (
                            getattr(_mem, "_arrays", None) if _mem is not None else None
                        )
                        if isinstance(_arrs, dict):
                            _stop_sh = getattr(_mem, "_stop_sharing", None)
                            if callable(_stop_sh):
                                try:
                                    _stop_sh()
                                except Exception:
                                    pass
                            for kp in _to_drop:
                                _arrs.pop(f"{_bn_e}:{kp}", None)
                            for _fn_n in (
                                "_stop_sharing_dropped_keys",
                                "_unmark_dropped_keys",
                                "_forget_dropped_numbers",
                            ):
                                _fn = getattr(_mem, _fn_n, None)
                                if callable(_fn):
                                    try:
                                        _fn()
                                    except Exception:
                                        pass
                if isinstance(_fc_del, dict):
                    for _ck in [
                        ck
                        for ck in list(_fc_del.keys())
                        if isinstance(ck, tuple)
                        and len(ck) >= 2
                        and ck[0] == _dv
                        and ck[1] not in _all_in_ps
                    ]:
                        _fc_del.pop(_ck, None)
            except Exception:
                pass

    def _post_holder_del_pre1989(holder_obj, period=None, branch_name="default"):
        _rec_del = getattr(holder_obj, "_ltss_set_inputs", None)
        if _rec_del:
            _p_del = pe_periods.period(period) if period is not None else None
            holder_obj._ltss_set_inputs = frozenset(
                bp
                for bp in _rec_del
                if not (
                    isinstance(bp, tuple)
                    and len(bp) >= 2
                    and bp[0] == branch_name
                    and (_p_del is None or bp[1] == _p_del)
                )
            )
        _invalidate_pre1989_on_delete(
            holder_obj, period=period, branch_name=branch_name
        )

    orig_holder_del = getattr(CoreHolder, "_delete_arrays", None)
    if callable(orig_holder_del) and not getattr(
        orig_holder_del, "_clears_ltss_bound_exact64", False
    ):

        @wraps(orig_holder_del)
        def del_holder_with_ltss_bound(
            self, period=None, branch_name="default", *args, **kwargs
        ):
            res = orig_holder_del(self, period, branch_name, *args, **kwargs)
            _evict_ltss_on_delete(self, period=period, branch_name=branch_name)
            _post_holder_del_pre1989(self, period=period, branch_name=branch_name)
            return res

        del_holder_with_ltss_bound._clears_ltss_bound_exact64 = True
        CoreHolder._delete_arrays = del_holder_with_ltss_bound

    orig_holder_pub_del = getattr(CoreHolder, "delete_arrays", None)
    if callable(orig_holder_pub_del) and not getattr(
        orig_holder_pub_del, "_clears_ltss_bound_exact64", False
    ):

        @wraps(orig_holder_pub_del)
        def del_pub_holder_with_ltss_bound(
            self, period=None, branch_name="default", *args, **kwargs
        ):
            res = orig_holder_pub_del(self, period, branch_name, *args, **kwargs)
            _evict_ltss_on_delete(self, period=period, branch_name=branch_name)
            _post_holder_del_pre1989(self, period=period, branch_name=branch_name)
            return res

        del_pub_holder_with_ltss_bound._clears_ltss_bound_exact64 = True
        CoreHolder.delete_arrays = del_pub_holder_with_ltss_bound
