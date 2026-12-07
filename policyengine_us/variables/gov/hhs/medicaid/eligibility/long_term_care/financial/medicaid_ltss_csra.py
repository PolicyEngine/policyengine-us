from contextvars import ContextVar

from policyengine_us.model_api import *

_RESIDUAL_PROBE_STACK = ContextVar("ltss_residual_probe_stack", default=frozenset())
_SNAP_MARKER_VAR = "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
_PRIOR_AWARD_MARKER_VAR = "nm_medicaid_ltss_prior_csra_award_explicit_marker"


def _is_variable_abolished(sim, var_name, period):
    """Return True iff Core neutralizes, deletes, or abolishes `var_name` at `period`."""
    if sim is None:
        return False
    var_obj = sim.tax_benefit_system.variables.get(var_name)
    if (
        var_obj is None
        or getattr(var_obj, "is_neutralized", False)
        or getattr(var_obj, "is_deleted", False)
    ):
        return True
    try:
        from policyengine_core.simulations.simulation import _untraced

        return bool(
            _untraced(sim.tax_benefit_system.parameters(period)).gov.abolitions[
                var_name
            ]
        )
    except Exception:
        return False


def _core_latest_input_key(p_item, def_period):
    try:
        from policyengine_core.simulations.simulation import (
            _latest_input_key as _pe_latest_input_key,
        )

        return _pe_latest_input_key(p_item, def_period)
    except ImportError:
        from policyengine_core import periods as _pe_periods

        return (
            p_item.unit == def_period,
            p_item.start,
            p_item.stop,
            _pe_periods.unit_weight(p_item.unit),
            str(p_item),
        )


def _core_uprating_factor(sim, var_obj, src_p, period):
    """Return (float_factor, Fraction_factor) matching Core 3.40.0 uprating."""
    from fractions import Fraction
    from policyengine_core.parameters import get_parameter
    from policyengine_core.simulations.simulation import _uprating_index_value

    try:
        up_param = get_parameter(sim.tax_benefit_system.parameters, var_obj.uprating)
        v_last = _uprating_index_value(up_param, src_p.start)
        v_this = _uprating_index_value(up_param, period.start)
        if v_last is None or v_this is None or v_last == 0:
            return 1.0, Fraction(1, 1)
        return float(v_this) / float(v_last), Fraction(str(v_this)) / Fraction(
            str(v_last)
        )
    except Exception:
        return 1.0, Fraction(1, 1)


def _core_selected_input_with_uprating(sim, var_name, period, branch_name):
    """Return (src_p, uprate_factor, uprate_frac) matching Core 3.40.0's selector."""
    from fractions import Fraction

    if sim is None:
        return None, 1.0, Fraction(1, 1)
    holder = sim.get_holder(var_name)
    var_obj = sim.tax_benefit_system.variables.get(var_name)
    if holder is None or var_obj is None:
        return None, 1.0, Fraction(1, 1)
    in_ps = list(holder.get_input_periods(branch_name=branch_name))
    if not in_ps:
        return None, 1.0, Fraction(1, 1)
    if period in in_ps:
        return period, 1.0, Fraction(1, 1)
    try:
        from policyengine_core.simulations.simulation import (
            _latest_input_key as _core_latest_input_key,
        )
    except ImportError:
        from policyengine_core import periods as _pe_periods

        def _core_latest_input_key(p_item, def_period):
            return (
                p_item.unit == def_period,
                p_item.start,
                p_item.stop,
                _pe_periods.unit_weight(p_item.unit),
                str(p_item),
            )

    def_period = getattr(var_obj, "definition_period", period.unit)
    # Core 3.40.0 uprating runs BEFORE auto-carry-over and selects strictly
    # from earlier same-unit inputs (p_in.start < period.start).
    if getattr(var_obj, "uprating", None) is not None:
        earlier_uprate = [
            p_in
            for p_in in in_ps
            if p_in.unit == def_period and p_in.start < period.start
        ]
        if earlier_uprate:
            selected_up = max(
                earlier_uprate,
                key=lambda p_in: _core_latest_input_key(p_in, def_period),
            )
            up_factor, up_frac = _core_uprating_factor(
                sim, var_obj, selected_up, period
            )
            return selected_up, up_factor, up_frac
    if (
        not getattr(sim.tax_benefit_system, "auto_carry_over_input_variables", True)
        or getattr(var_obj, "calculate_output", None) is not None
    ):
        return None, 1.0, Fraction(1, 1)
    carried = max(
        (p_in for p_in in in_ps if p_in.start <= period.start),
        key=lambda p_in: _core_latest_input_key(p_in, def_period),
        default=None,
    )
    return carried, 1.0, Fraction(1, 1)


def _core_selected_input_period(sim, var_name, period, branch_name):
    """Match policyengine-core 3.40.0's exact input period selector (uprating BEFORE auto-carry-over)."""
    src_p, up_factor, _ = _core_selected_input_with_uprating(
        sim, var_name, period, branch_name
    )
    if src_p is not None and up_factor != 1.0:
        return None
    return src_p


def _core_formula_returns_none_mask(sim, var_obj, population, period):
    """Return (returns_none, defined_mask) matching Core's defined_for + _run_formula behavior."""
    active_stack = _RESIDUAL_PROBE_STACK.get()
    if sim is None or var_obj is None or var_obj.name in active_stack:
        return False, None
    defined_mask = None
    defined_for = getattr(var_obj, "defined_for", None)
    if defined_for is not None:
        try:
            defined_mask = np.asarray(
                sim.calculate(defined_for, period, map_to=var_obj.entity.key) > 0,
                dtype=bool,
            )
            if np.all(~defined_mask):
                return False, defined_mask
        except Exception:
            return False, None
    from policyengine_core.simulations.simulation import _formula_simulation

    tok_probe = _RESIDUAL_PROBE_STACK.set(active_stack | {var_obj.name})
    tok_sim = _formula_simulation.set(sim)
    try:
        probe_arr = sim._run_formula(var_obj, population, period)
    except Exception:
        return False, defined_mask
    finally:
        _formula_simulation.reset(tok_sim)
        _RESIDUAL_PROBE_STACK.reset(tok_probe)
    return probe_arr is None, defined_mask


def _core_formula_returns_none(sim, var_obj, population, period):
    """Return True iff Core's formula evaluation for `var_obj` at `period` returns None."""
    is_none, _ = _core_formula_returns_none_mask(sim, var_obj, population, period)
    return is_none


def _residual_period_match(person, period, src_var_name, res_var_name, has_calc):
    """Return (nonzero_ok, exact_zero_ok, src_p, matched_res_arr, preserve_exact_f32).

    - Honors Core abolitions / neutralization / deletion before reading inputs.
    - Matches Core's exact input selection (uprating precedence before carry-over):
      flat-index uprating (`factor == 1.0`, including across years) preserves the
      source residual unchanged; non-unit uprating (`factor != 1.0`) flags
      `preserve_exact_f32=True` so callers compute exact uprated float64 values.
    - Intersects carried/uprated precision with Core's `defined_for` mask even
      for input-only variables (`has_calc=False`).
    - Ignores future residuals (`rp.start > period.start`) when evaluating
      legacy `exact_zero_ok`.
    """
    sim = getattr(person, "simulation", None)
    if sim is None:
        return False, False, None, None, False
    if _is_variable_abolished(sim, src_var_name, period):
        return False, False, None, None, True
    bn = getattr(sim, "branch_name", "default")
    src_p, up_factor, _ = _core_selected_input_with_uprating(
        sim, src_var_name, period, bn
    )
    defined_mask = None
    if src_p is None:
        # No matching input; if computed by an active formula, preserve exact float32.
        return False, False, None, None, bool(has_calc)
    var_obj = sim.tax_benefit_system.variables.get(src_var_name)
    if src_p != period:
        if has_calc:
            is_none, defined_mask = _core_formula_returns_none_mask(
                sim, var_obj, person, period
            )
            if not is_none:
                return False, False, None, None, True
        else:
            defined_for = getattr(var_obj, "defined_for", None)
            if defined_for is not None:
                try:
                    defined_mask = np.asarray(
                        sim.calculate(defined_for, period, map_to=var_obj.entity.key)
                        > 0,
                        dtype=bool,
                    )
                    if np.all(~defined_mask):
                        return False, False, None, None, True
                except Exception:
                    defined_mask = None
        if up_factor != 1.0:
            return False, False, src_p, None, True
    res_h = sim.get_holder(res_var_name)
    res_in_ps = (
        set(res_h.get_input_periods(branch_name=bn)) if res_h is not None else set()
    )
    prior_res_in_ps = {rp for rp in res_in_ps if rp.start <= period.start}
    has_stored_res = src_p in res_in_ps
    matched_res_arr = None
    if has_stored_res and res_h is not None:
        arr = res_h.get_array(src_p, branch_name=bn)
        if arr is not None:
            matched_res_arr = np.asarray(arr, dtype=np.float32)
    nonzero_ok = has_stored_res and matched_res_arr is not None
    exact_zero_ok = nonzero_ok or (not prior_res_in_ps)
    preserve_exact_f32 = False
    if defined_mask is not None:
        nonzero_ok = np.asarray(defined_mask, dtype=bool) & bool(nonzero_ok)
        exact_zero_ok = np.asarray(defined_mask, dtype=bool) & bool(exact_zero_ok)
        preserve_exact_f32 = ~np.asarray(defined_mask, dtype=bool)
    return nonzero_ok, exact_zero_ok, src_p, matched_res_arr, preserve_exact_f32


def _recover_unique_cent64(values):
    arr32 = np.asarray(values, dtype=np.float32)
    arr64 = arr32.astype(np.float64)
    rounded = np.round(arr64, 2)
    unique_cent = (
        (rounded.astype(np.float32) == arr32)
        & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
        & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
    )
    return np.where(unique_cent, rounded, arr64)


def _exact_input_at_period64(sim, var_name, src_p, branch_name):
    """Return (src_exact64, has_exact_decimal_mask) for a stored input period `src_p`."""
    holder = sim.get_holder(var_name)
    if holder is None:
        return None, None
    src_raw = holder.get_array(src_p, branch_name=branch_name)
    if src_raw is None:
        return None, None
    src_f32 = np.asarray(src_raw, dtype=np.float32)
    res_var_name = f"{var_name}_precision_residual"
    res_h = (
        sim.get_holder(res_var_name)
        if res_var_name in sim.tax_benefit_system.variables
        else None
    )
    res_in_ps = (
        set(res_h.get_input_periods(branch_name=branch_name))
        if res_h is not None
        else set()
    )
    prior_res_in_ps = {rp for rp in res_in_ps if rp.start <= src_p.start}
    has_stored_res = src_p in res_in_ps
    src_res = None
    if has_stored_res and res_h is not None:
        r_arr = res_h.get_array(src_p, branch_name=branch_name)
        if r_arr is not None:
            src_res = np.asarray(r_arr, dtype=np.float32)
    if src_res is None:
        src_res = np.zeros_like(src_f32)
        has_stored_res = False
    res_valid = (
        has_stored_res
        & np.isfinite(src_res)
        & (src_res != 0.0)
        & (
            np.abs(src_res.astype(np.float64))
            <= 0.51 * np.spacing(np.abs(src_f32)).astype(np.float64)
        )
    )
    exact_zero_in = (has_stored_res or (not prior_res_in_ps)) & (src_res == 0.0)
    raw_ex = src_f32.astype(np.float64) + src_res.astype(np.float64)
    r2 = np.round(raw_ex, 2)
    snapped = np.where(np.abs(raw_ex - r2) <= 1e-5, r2, np.round(raw_ex, 6))
    rec_cent = _recover_unique_cent64(src_f32)
    src_exact64 = np.where(
        res_valid,
        snapped,
        np.where(exact_zero_in, src_f32.astype(np.float64), rec_cent),
    )
    is_decimal = res_valid | (~exact_zero_in)
    return src_exact64, is_decimal


def _compute_uprated_exact(
    sim, var_name, period, val_f32, defined_mask=None, return_fractions=False
):
    """Compute exact float64 (and optional exact Fraction list) for a non-unit Core uprated input."""
    from fractions import Fraction

    base64 = val_f32.astype(np.float64)
    none_fracs = [None] * base64.size if return_fractions else None
    bn = getattr(sim, "branch_name", "default")
    src_p, up_factor, up_frac = _core_selected_input_with_uprating(
        sim, var_name, period, bn
    )
    if src_p is None or src_p == period or up_factor == 1.0:
        return (base64, none_fracs) if return_fractions else base64
    src_exact64, is_decimal = _exact_input_at_period64(sim, var_name, src_p, bn)
    if src_exact64 is None:
        return (base64, none_fracs) if return_fractions else base64
    out64 = np.empty(src_exact64.shape, dtype=np.float64)
    flat_src = src_exact64.ravel()
    flat_dec = np.broadcast_to(is_decimal, src_exact64.shape).ravel()
    flat_out = out64.ravel()
    raw_fracs = [None] * flat_src.size if return_fractions else None
    for i in range(flat_src.size):
        x = float(flat_src[i])
        if not np.isfinite(x):
            flat_out[i] = x * up_factor
        elif flat_dec[i]:
            fx = Fraction(f"{x:.6f}") * up_frac
            flat_out[i] = float(fx)
            if return_fractions:
                raw_fracs[i] = fx
        else:
            fx = Fraction(x) * up_frac
            flat_out[i] = float(fx)
            if return_fractions:
                raw_fracs[i] = fx
    out64 = np.broadcast_to(out64, val_f32.shape)
    within_tol = np.isfinite(out64) & (
        np.abs(out64 - base64)
        <= np.maximum(
            2.5 * np.spacing(np.abs(val_f32)).astype(np.float64),
            1e-9,
        )
    )
    if defined_mask is not None:
        within_tol = within_tol & defined_mask
    res64 = np.where(within_tol, out64, base64)
    if not return_fractions:
        return res64
    flat_tol = within_tol.ravel()
    if len(raw_fracs) == 1 and flat_tol.size > 1:
        raw_fracs = raw_fracs * flat_tol.size
    out_fracs = [
        raw_fracs[i] if (flat_tol[i] and i < len(raw_fracs)) else None
        for i in range(flat_tol.size)
    ]
    return res64, out_fracs


def _compute_uprated_exact64(sim, var_name, period, val_f32, defined_mask=None):
    return _compute_uprated_exact(
        sim,
        var_name,
        period,
        val_f32,
        defined_mask=defined_mask,
        return_fractions=False,
    )


def _float64_to_exact_fraction(x):
    from fractions import Fraction

    fx = float(x)
    r2 = round(fx, 2)
    if abs(fx - r2) <= 1e-5:
        return Fraction(f"{r2:.2f}")
    return Fraction(str(fx))


def _probe_exact_adds_subtracts(
    sim, var_obj, person, period, parameters, val_f32, defined_mask, return_fractions
):
    """Evaluate Core's adds/subtracts in float64 (and optional exact Fractions)."""
    from fractions import Fraction
    from policyengine_core.parameters import get_parameter

    base64 = val_f32.astype(np.float64)
    none_fracs = [None] * base64.size if return_fractions else None
    adds_attr = getattr(var_obj, "adds", None)
    subs_attr = getattr(var_obj, "subtracts", None)
    has_adds = adds_attr is not None and len(adds_attr) > 0
    has_subs = subs_attr is not None and len(subs_attr) > 0
    if not has_adds and not has_subs:
        return None
    n = base64.size
    acc64 = np.zeros(val_f32.shape, dtype=np.float64)
    term_ulp_budget = np.zeros(val_f32.shape, dtype=np.float64)
    acc_fracs = [Fraction(0, 1)] * n if return_fractions else None
    frac_ok = return_fractions

    def _resolve_list(attr):
        if isinstance(attr, str):
            p_node = get_parameter(sim.tax_benefit_system.parameters, attr)
            return list(p_node(period.start))
        return list(attr)

    try:
        terms = []
        if has_adds:
            for item in _resolve_list(adds_attr):
                terms.append((1, item))
        if has_subs:
            for item in _resolve_list(subs_attr):
                terms.append((-1, item))
        for sign, item in terms:
            if item in sim.tax_benefit_system.variables:
                c_raw = sim.calculate(item, period, map_to=var_obj.entity.key)
                c_raw_arr = np.asarray(c_raw)
                if c_raw_arr.dtype.kind in "iu":
                    # Preserve exact integer arithmetic (e.g. 2000 + 16777217 -
                    # 16777216 = 2001) without narrowing to float32.
                    c_i64 = np.broadcast_to(c_raw_arr.astype(np.int64), val_f32.shape)
                    c_ex64 = c_i64.astype(np.float64)
                    c_f32 = c_ex64.astype(np.float32)
                    c_fracs = (
                        [Fraction(int(x)) for x in c_i64.ravel()] if frac_ok else None
                    )
                else:
                    c_f32 = np.broadcast_to(
                        np.asarray(c_raw, dtype=np.float32), val_f32.shape
                    )
                    c_var = sim.tax_benefit_system.variables[item]
                    c_fracs = None
                    if c_var.entity.key == var_obj.entity.key:
                        if (
                            f"{item}_precision_residual"
                            in sim.tax_benefit_system.variables
                        ):
                            c_ex64 = _apply_precision_residual64(
                                person, period, c_f32, item, parameters=parameters
                            )
                            if frac_ok:
                                _, c_fracs = _probe_exact_formula(
                                    person,
                                    period,
                                    parameters,
                                    item,
                                    c_f32,
                                    return_fractions=True,
                                )
                        else:
                            if frac_ok:
                                c_ex64, c_fracs = _probe_exact_formula(
                                    person,
                                    period,
                                    parameters,
                                    item,
                                    c_f32,
                                    return_fractions=True,
                                )
                            else:
                                c_ex64 = _probe_exact_formula64(
                                    person, period, parameters, item, c_f32
                                )
                    else:
                        c_ex64 = c_f32.astype(np.float64)
                acc64 = acc64 + sign * c_ex64
                # Account for both operand representation rounding, intermediate
                # float32 accumulation rounding at running magnitude (e.g.
                # $2,000 + $150,000 + 10*$0.0078125 - $150,000), and any
                # cancellation error inherited from a nested adds/subtracts child.
                step_mag = np.maximum(
                    np.abs(c_f32),
                    np.abs(np.asarray(acc64, dtype=np.float32)),
                )
                child_diff = np.abs(c_ex64 - c_f32.astype(np.float64))
                term_ulp_budget = (
                    term_ulp_budget
                    + 0.6 * np.spacing(np.abs(c_f32)).astype(np.float64)
                    + 0.6 * np.spacing(step_mag).astype(np.float64)
                    + child_diff
                )
                if frac_ok:
                    flat_c = c_ex64.ravel()
                    for i in range(n):
                        if c_fracs is not None and c_fracs[i] is not None:
                            cf = c_fracs[i]
                        elif np.isfinite(flat_c[i]):
                            cf = _float64_to_exact_fraction(flat_c[i])
                        else:
                            frac_ok = False
                            break
                        acc_fracs[i] = acc_fracs[i] + sign * cf
            else:
                p_node = get_parameter(sim.tax_benefit_system.parameters, item)
                pv = p_node(period.start)
                pv_f = float(pv)
                acc64 = acc64 + sign * pv_f
                step_mag_p = np.maximum(
                    np.float32(abs(pv_f)),
                    np.abs(np.asarray(acc64, dtype=np.float32)),
                )
                term_ulp_budget = (
                    term_ulp_budget
                    + 0.6 * float(np.spacing(np.float32(abs(pv_f))))
                    + 0.6 * np.spacing(step_mag_p).astype(np.float64)
                )
                if frac_ok:
                    if np.isfinite(pv_f):
                        pf = Fraction(str(pv))
                        for i in range(n):
                            acc_fracs[i] = acc_fracs[i] + sign * pf
                    else:
                        frac_ok = False
    except Exception:
        return (base64, none_fracs) if return_fractions else base64
    within_ulp = np.isfinite(acc64) & (
        np.abs(acc64 - base64)
        <= np.maximum(
            2.5 * np.spacing(np.abs(val_f32)).astype(np.float64) + term_ulp_budget,
            1e-9,
        )
    )
    if defined_mask is not None:
        within_ulp = within_ulp & defined_mask
    res64 = np.where(within_ulp, acc64, base64)
    if not return_fractions:
        return res64
    flat_u = within_ulp.ravel()
    out_fracs = [acc_fracs[i] if (frac_ok and flat_u[i]) else None for i in range(n)]
    return res64, out_fracs


def _probe_exact_formula(
    person, period, parameters, var_name, val_f32, return_fractions=False
):
    """Evaluate an active variable formula, adds/subtracts, or non-unit uprating in float64 / exact Fraction."""
    base64 = val_f32.astype(np.float64)
    none_fracs = [None] * base64.size if return_fractions else None
    sim = getattr(person, "simulation", None)
    active_stack = _RESIDUAL_PROBE_STACK.get()
    if sim is None or var_name in active_stack:
        return (base64, none_fracs) if return_fractions else base64
    if _is_variable_abolished(sim, var_name, period):
        return (base64, none_fracs) if return_fractions else base64
    var_obj = sim.tax_benefit_system.variables.get(var_name)
    if var_obj is None:
        return (base64, none_fracs) if return_fractions else base64
    var_h = sim.get_holder(var_name)
    bn_probe = getattr(sim, "branch_name", "default")
    if var_h is not None and period in set(
        var_h.get_input_periods(branch_name=bn_probe)
    ):
        return (base64, none_fracs) if return_fractions else base64
    defined_mask = None
    defined_for = getattr(var_obj, "defined_for", None)
    if defined_for is not None:
        try:
            defined_mask = np.asarray(
                sim.calculate(defined_for, period, map_to=var_obj.entity.key) > 0,
                dtype=bool,
            )
            if np.all(~defined_mask):
                return (base64, none_fracs) if return_fractions else base64
        except Exception:
            return (base64, none_fracs) if return_fractions else base64
    ref_fn = var_obj.get_formula(period)
    if ref_fn is None:
        tok_probe = _RESIDUAL_PROBE_STACK.set(active_stack | {var_name})
        try:
            as_res = _probe_exact_adds_subtracts(
                sim,
                var_obj,
                person,
                period,
                parameters,
                val_f32,
                defined_mask,
                return_fractions,
            )
        finally:
            _RESIDUAL_PROBE_STACK.reset(tok_probe)
        if as_res is not None:
            return as_res
        if getattr(var_obj, "uprating", None) is not None:
            return _compute_uprated_exact(
                sim,
                var_name,
                period,
                val_f32,
                defined_mask=defined_mask,
                return_fractions=return_fractions,
            )
        return (base64, none_fracs) if return_fractions else base64
    import inspect as _inspect
    from policyengine_core.simulations.simulation import _formula_simulation

    tok_probe = _RESIDUAL_PROBE_STACK.set(active_stack | {var_name})
    tok_sim = _formula_simulation.set(sim)
    try:
        sig = _inspect.signature(ref_fn)
        pos = [
            pr
            for pr in sig.parameters.values()
            if pr.kind
            in (
                _inspect.Parameter.POSITIONAL_ONLY,
                _inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
        ]
        has_varargs = any(
            pr.kind == _inspect.Parameter.VAR_POSITIONAL
            for pr in sig.parameters.values()
        )
        if len(pos) >= 3 or has_varargs:
            raw_ref = ref_fn(person, period, parameters)
        else:
            raw_ref = ref_fn(person, period)
    except Exception:
        return (base64, none_fracs) if return_fractions else base64
    finally:
        _formula_simulation.reset(tok_sim)
        _RESIDUAL_PROBE_STACK.reset(tok_probe)
    if raw_ref is None:
        if getattr(var_obj, "uprating", None) is not None:
            return _compute_uprated_exact(
                sim,
                var_name,
                period,
                val_f32,
                defined_mask=defined_mask,
                return_fractions=return_fractions,
            )
        return (base64, none_fracs) if return_fractions else base64
    try:
        ref64 = np.broadcast_to(np.asarray(raw_ref, dtype=np.float64), val_f32.shape)
    except Exception:
        return (base64, none_fracs) if return_fractions else base64
    within_ulp = np.isfinite(ref64) & (
        np.abs(ref64 - base64) <= 0.51 * np.spacing(np.abs(val_f32)).astype(np.float64)
    )
    if defined_mask is not None:
        within_ulp = within_ulp & defined_mask
    res64 = np.where(within_ulp, ref64, base64)
    if not return_fractions:
        return res64
    flat_u = within_ulp.ravel()
    flat_r = ref64.ravel()
    out_fracs = [
        _float64_to_exact_fraction(flat_r[i]) if flat_u[i] else None
        for i in range(flat_u.size)
    ]
    return res64, out_fracs


def _probe_exact_formula64(person, period, parameters, var_name, val_f32):
    return _probe_exact_formula(
        person, period, parameters, var_name, val_f32, return_fractions=False
    )


def _probe_exact_formula_fractions(person, period, parameters, var_name, val_f32):
    return _probe_exact_formula(
        person, period, parameters, var_name, val_f32, return_fractions=True
    )


def _apply_precision_residual64(person, period, raw_val, var_name, parameters=None):
    val_f32 = np.asarray(raw_val, dtype=np.float32)
    res_var_name = f"{var_name}_precision_residual"
    sim = getattr(person, "simulation", None)
    sim_vars = sim.tax_benefit_system.variables if sim is not None else {}
    v_obj = sim_vars.get(var_name)
    has_calc = v_obj is not None and (
        v_obj.get_formula(period) is not None
        or bool(getattr(v_obj, "adds", None))
        or bool(getattr(v_obj, "subtracts", None))
    )
    nonzero_ok, exact_zero_ok, _, matched_res, preserve_exact_f32 = (
        _residual_period_match(person, period, var_name, res_var_name, has_calc)
    )
    res_f32 = (
        matched_res
        if matched_res is not None
        else (
            np.asarray(person(res_var_name, period), dtype=np.float32)
            if res_var_name in sim_vars
            else np.zeros_like(val_f32)
        )
    )
    res_valid = (
        nonzero_ok
        & np.isfinite(res_f32)
        & (res_f32 != 0.0)
        & (
            np.abs(res_f32.astype(np.float64))
            <= 0.51 * np.spacing(np.abs(val_f32)).astype(np.float64)
        )
    )
    exact64 = val_f32.astype(np.float64) + res_f32.astype(np.float64)
    rounded2 = np.round(exact64, 2)
    snapped = np.where(
        np.abs(exact64 - rounded2) <= 1e-5, rounded2, np.round(exact64, 6)
    )
    if np.any(preserve_exact_f32):
        formula_exact64 = _probe_exact_formula64(
            person, period, parameters, var_name, val_f32
        )
    else:
        formula_exact64 = val_f32.astype(np.float64)
    exact_zero_in = exact_zero_ok & (res_f32 == 0.0)
    return np.where(
        res_valid,
        snapped,
        np.where(
            preserve_exact_f32,
            formula_exact64,
            np.where(
                exact_zero_in,
                val_f32.astype(np.float64),
                _recover_unique_cent64(val_f32),
            ),
        ),
    )


def _resolve_nm_prior_award_exact64(person, period, parameters):
    """Resolve `nm_medicaid_ltss_prior_csra_award` and its exact float64 value per applicant.

    In multi-person simulations, setting a later-period award for Applicant B
    pads Applicant A's later row with default `-1`. Walk all input periods
    `p_in <= period` in chronological Core precedence order and update each
    applicant's award + period-matched residual independently wherever >= 0.
    """
    var_name = "nm_medicaid_ltss_prior_csra_award"
    cur_raw = np.asarray(person(var_name, period), dtype=np.float32)
    cur_exact64 = _apply_precision_residual64(
        person, period, cur_raw, var_name, parameters=parameters
    )
    sim = getattr(person, "simulation", None)
    if sim is None or _is_variable_abolished(sim, var_name, period):
        return cur_raw >= 0, cur_exact64
    var_obj = sim.tax_benefit_system.variables.get(var_name)
    if var_obj is None:
        return cur_raw >= 0, cur_exact64
    has_calc = (
        var_obj.get_formula(period) is not None
        or bool(getattr(var_obj, "adds", None))
        or bool(getattr(var_obj, "subtracts", None))
    )
    defined_mask = None
    if has_calc:
        is_none, defined_mask = _core_formula_returns_none_mask(
            sim, var_obj, person, period
        )
        if not is_none:
            return cur_raw >= 0, cur_exact64
    else:
        defined_for = getattr(var_obj, "defined_for", None)
        if defined_for is not None:
            try:
                defined_mask = np.asarray(
                    sim.calculate(defined_for, period, map_to=var_obj.entity.key) > 0,
                    dtype=bool,
                )
            except Exception:
                defined_mask = None
    holder = sim.get_holder(var_name)
    if holder is None:
        return cur_raw >= 0, cur_exact64
    bn = getattr(sim, "branch_name", "default")
    in_ps = [
        p_in
        for p_in in holder.get_input_periods(branch_name=bn)
        if p_in.start <= period.start
    ]
    if not in_ps:
        return cur_raw >= 0, cur_exact64
    allow_carry = (
        getattr(sim.tax_benefit_system, "auto_carry_over_input_variables", True)
        and getattr(var_obj, "calculate_output", None) is None
    )
    has_uprating = getattr(var_obj, "uprating", None) is not None
    if not allow_carry and not has_uprating:
        return cur_raw >= 0, cur_exact64
    _sh = getattr(sim, "_store_history", None)
    if _sh is not None:
        from policyengine_core.data_storage.store_history import next_sequence_number

        _sh.record_derived(var_name, next_sequence_number())
    try:
        from policyengine_core.simulations.simulation import (
            _latest_input_key as _core_latest_input_key,
        )
    except ImportError:
        from policyengine_core import periods as _pe_periods

        def _core_latest_input_key(p_item, def_period):
            return (
                p_item.unit == def_period,
                p_item.start,
                p_item.stop,
                _pe_periods.unit_weight(p_item.unit),
                str(p_item),
            )

    def_period = getattr(var_obj, "definition_period", period.unit)
    in_ps_sorted = sorted(
        in_ps,
        key=lambda p_item: (
            p_item == period,
            _core_latest_input_key(p_item, def_period),
        ),
    )
    from fractions import Fraction

    prior_m_h = sim.get_holder(_PRIOR_AWARD_MARKER_VAR)
    prior_m_in_ps = (
        set(prior_m_h.get_input_periods(branch_name=bn))
        if prior_m_h is not None
        else set()
    )
    resolved_has = np.zeros(cur_raw.shape, dtype=bool)
    resolved_val64 = np.full(cur_raw.shape, -1.0, dtype=np.float64)
    for p_in in in_ps_sorted:
        if p_in != period and not allow_carry:
            if not (
                has_uprating and p_in.unit == def_period and p_in.start < period.start
            ):
                continue
        raw_p = holder.get_array(p_in, branch_name=bn)
        if raw_p is None:
            continue
        raw_p_f32 = np.asarray(raw_p, dtype=np.float32)
        p_exact64, p_is_dec = _exact_input_at_period64(sim, var_name, p_in, bn)
        if p_exact64 is None:
            continue
        if has_uprating and p_in.unit == def_period and p_in.start < period.start:
            up_factor, up_frac = _core_uprating_factor(sim, var_obj, p_in, period)
            if up_factor != 1.0:
                up_out = np.empty(p_exact64.shape, dtype=np.float64)
                flat_src = p_exact64.ravel()
                flat_dec = np.broadcast_to(p_is_dec, p_exact64.shape).ravel()
                flat_out = up_out.ravel()
                for i in range(flat_src.size):
                    x = float(flat_src[i])
                    if not np.isfinite(x):
                        flat_out[i] = x * up_factor
                    elif flat_dec[i]:
                        flat_out[i] = float(Fraction(f"{x:.6f}") * up_frac)
                    else:
                        flat_out[i] = float(Fraction(x) * up_frac)
                p_exact64 = up_out
        if p_in in prior_m_in_ps:
            pm_arr = prior_m_h.get_array(p_in, branch_name=bn)
            if pm_arr is not None:
                row_explicit = np.asarray(pm_arr, dtype=bool)
                row_set = row_explicit & (raw_p_f32 >= 0)
                row_reset = row_explicit & (raw_p_f32 < 0)
            else:
                row_set = raw_p_f32 >= 0
                row_reset = np.zeros(cur_raw.shape, dtype=bool)
        else:
            # Legacy pre-marker dumps cannot distinguish an explicit -1 reset
            # from Core's -1 padding for unrelated applicants; treat unmarked
            # negative rows as padding rather than erasing an earlier award.
            row_set = raw_p_f32 >= 0
            row_reset = np.zeros(cur_raw.shape, dtype=bool)
        if p_in != period and defined_mask is not None:
            row_set = row_set & defined_mask
            row_reset = row_reset & defined_mask
        resolved_has = np.where(row_set, True, np.where(row_reset, False, resolved_has))
        resolved_val64 = np.where(
            row_set, p_exact64, np.where(row_reset, -1.0, resolved_val64)
        )
    return resolved_has, resolved_val64


def _resolve_snapshot_exact64(
    person,
    target_period,
    parameters,
    fallback_arr=None,
    exact_span_period=None,
    active_rows=None,
):
    """Resolve each applicant's first-institutionalization snapshot at
    ``target_period`` in float64, isolating per-applicant sparse input periods
    and honoring ``defined_for``, ``end``, ``is_neutralized``, abolitions, and
    ``default_value`` on reforms."""
    snap_var_name = (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    )
    sim = getattr(person, "simulation", None)
    if sim is None:
        raw = person(snap_var_name, target_period)
        return _apply_precision_residual64(
            person, target_period, raw, snap_var_name, parameters=parameters
        )
    branch_name = getattr(sim, "branch_name", "default")
    snap_h = sim.get_holder(snap_var_name)
    snap_v = sim.tax_benefit_system.variables.get(snap_var_name)
    if snap_v is None:
        raw = person(snap_var_name, target_period)
        return _apply_precision_residual64(
            person, target_period, raw, snap_var_name, parameters=parameters
        )
    snap_fn = snap_v.get_formula(target_period)
    snap_has_calc = snap_fn is None and (
        bool(getattr(snap_v, "adds", None)) or bool(getattr(snap_v, "subtracts", None))
    )
    snap_default = float(getattr(snap_v, "default_value", 0.0))
    shape = (person.count,)
    # Check neutralization / abolition / end date before inspecting inputs or probing reforms
    snap_abol = False
    try:
        ab_p = parameters(target_period).gov.abolitions
        snap_abol = snap_var_name in ab_p and bool(ab_p[snap_var_name])
    except Exception:
        pass
    if snap_abol:
        return np.full(shape, snap_default, dtype=np.float64)
    if getattr(snap_v, "is_neutralized", False):
        return np.full(shape, snap_default, dtype=np.float64)
    snap_end = getattr(snap_v, "end", None)
    if snap_end is not None and str(snap_end) < str(target_period.start):
        return np.full(shape, snap_default, dtype=np.float64)
    # Inspect explicit stored inputs BEFORE calling person(snap_var_name, target_period)
    # or probing snap_fn so side-effecting None-returning reforms and adds+defined_for
    # reforms never overwrite or bypass a stored exact-span or same-month snapshot.
    has_snap_row = np.zeros(shape, dtype=bool)
    has_same_month_snap = np.zeros(shape, dtype=bool)
    has_nonzero_snap_row = np.zeros(shape, dtype=bool)
    resolved_snap = np.full(shape, snap_default, dtype=np.float64)
    if snap_h is not None:
        snap_m_h = sim.get_holder(_SNAP_MARKER_VAR)
        snap_def_p = getattr(snap_v, "definition_period", None)
        snap_has_up = getattr(snap_v, "uprating", None) is not None
        can_auto_carry = (
            bool(
                getattr(
                    sim.tax_benefit_system,
                    "auto_carry_over_input_variables",
                    True,
                )
            )
            and getattr(snap_v, "calculate_output", None) is None
        )
        cand_sps = [
            sp
            for sp in snap_h.get_input_periods(branch_name=branch_name)
            if sp == target_period
            or (exact_span_period is not None and sp == exact_span_period)
            or (can_auto_carry and sp.start <= target_period.start)
            or (
                snap_has_up and sp.unit == snap_def_p and sp.start < target_period.start
            )
        ]
        try:
            from policyengine_core.simulations.simulation import (
                _latest_input_key as _core_latest_input_key,
            )
        except ImportError:
            from policyengine_core import periods as _pe_periods

            def _core_latest_input_key(p_item, def_period):
                return (
                    p_item.unit == def_period,
                    p_item.start,
                    p_item.stop,
                    _pe_periods.unit_weight(p_item.unit),
                    str(p_item),
                )

        def _is_uprate_cand(sp):
            return (
                snap_has_up and sp.unit == snap_def_p and sp.start < target_period.start
            )

        cand_sps.sort(
            key=lambda sp: (
                3
                if (exact_span_period is not None and sp == exact_span_period)
                else (2 if sp == target_period else (1 if _is_uprate_cand(sp) else 0)),
                _core_latest_input_key(sp, snap_def_p),
            )
        )
        snap_res_h = sim.get_holder(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
        )

        def _scan_snap_periods(periods_to_scan, lock_mask=None):
            nonlocal \
                resolved_snap, \
                has_snap_row, \
                has_same_month_snap, \
                has_nonzero_snap_row
            snap_m_in_now = (
                set(snap_m_h.get_input_periods(branch_name=branch_name))
                if snap_m_h is not None
                else set()
            )
            snap_res_in_now = (
                set(snap_res_h.get_input_periods(branch_name=branch_name))
                if snap_res_h is not None
                else set()
            )
            for sp in periods_to_scan:
                sp_exact64, sp_is_dec = _exact_input_at_period64(
                    sim,
                    snap_var_name,
                    sp,
                    branch_name,
                )
                if sp_exact64 is None:
                    continue
                raw_arr_sp = snap_h.get_array(sp, branch_name=branch_name)
                raw_cmp = (
                    np.asarray(raw_arr_sp, dtype=np.float64)
                    if raw_arr_sp is not None
                    else sp_exact64
                )
                snap_res_arr = (
                    snap_res_h.get_array(sp, branch_name=branch_name)
                    if snap_res_h is not None and sp in snap_res_in_now
                    else None
                )
                # Same-period precision residuals are recorded strictly for explicit
                # non-float32-exact inputs (never for Core-padded default rows), so a
                # nonzero residual at period `sp` identifies an explicit entry even when
                # its value equals a non-float32-exact reformed default_value.
                has_distinct_res = (
                    np.asarray(snap_res_arr, dtype=np.float64) != 0.0
                    if snap_res_arr is not None
                    else np.zeros(raw_cmp.shape, dtype=bool)
                )
                snap_default_f32 = float(np.float32(snap_default))
                is_default_pad = (~has_distinct_res) & (
                    (raw_cmp == snap_default) | (raw_cmp == snap_default_f32)
                )
                not_default_row = ~is_default_pad
                if (
                    snap_has_up
                    and sp.unit == snap_def_p
                    and sp.start < target_period.start
                ):
                    up_f, up_fr = _core_uprating_factor(sim, snap_v, sp, target_period)
                    if up_f != 1.0:
                        from fractions import Fraction

                        up_o = np.empty(sp_exact64.shape, dtype=np.float64)
                        fl_s = sp_exact64.ravel()
                        fl_d = np.broadcast_to(sp_is_dec, sp_exact64.shape).ravel()
                        fl_o = up_o.ravel()
                        for i_u in range(fl_s.size):
                            xv = float(fl_s[i_u])
                            if not np.isfinite(xv):
                                fl_o[i_u] = xv * up_f
                            elif fl_d[i_u]:
                                fl_o[i_u] = float(Fraction(f"{xv:.6f}") * up_fr)
                            else:
                                fl_o[i_u] = float(Fraction(xv) * up_fr)
                        sp_exact64 = up_o
                if sp in snap_m_in_now:
                    sm_arr = snap_m_h.get_array(sp, branch_name=branch_name)
                    row_exp = (
                        np.asarray(sm_arr, dtype=bool)
                        if sm_arr is not None
                        else (~has_nonzero_snap_row) | not_default_row
                    )
                else:
                    # Legacy unmarked input arrays: Core pads omitted rows with
                    # default_value (stored in float32); never let a padded default
                    # in a later period overwrite an applicant's earlier explicit
                    # snapshot (even under reformed defaults or uprating).
                    row_exp = (~has_nonzero_snap_row) | not_default_row
                if lock_mask is not None:
                    row_exp = row_exp & (~lock_mask)
                resolved_snap = np.where(row_exp, sp_exact64, resolved_snap)
                has_snap_row = has_snap_row | row_exp
                if sp == target_period or (
                    exact_span_period is not None and sp == exact_span_period
                ):
                    has_same_month_snap = has_same_month_snap | row_exp
                has_nonzero_snap_row = has_nonzero_snap_row | (
                    row_exp & not_default_row
                )

        pre_probe_snap_ps = set(cand_sps)
        _scan_snap_periods(cand_sps)
    if np.all(has_same_month_snap):
        return resolved_snap
    # Evaluate defined_for mask at target_period if reformed with defined_for.
    # Match PolicyEngine Core semantics: numeric defined_for checks > 0
    # (excluding negative values such as -1).
    df_spec = getattr(snap_v, "defined_for", None)

    def _eval_df_mask(use_isolated_clone=False):
        if df_spec is None:
            return None
        try:
            df_name = (
                df_spec if isinstance(df_spec, str) else getattr(df_spec, "name", None)
            )
            if df_name is not None:
                eval_sim = sim
                if (
                    use_isolated_clone
                    and getattr(sim, "parent_branch", None) is not None
                ):
                    try:
                        eval_sim = sim.clone(clone_tax_benefit_system=False)
                    except TypeError:
                        eval_sim = sim.clone()
                    eval_bns = {getattr(eval_sim, "branch_name", "default"), "default"}
                    for _pop_c in getattr(eval_sim, "populations", {}).values():
                        for _vn_c, _h_c in getattr(_pop_c, "_holders", {}).items():
                            if _vn_c in (snap_var_name, "medicaid_ltss_csra"):
                                continue
                            for _ebn_c in eval_bns:
                                try:
                                    _kp_c = set(
                                        _h_c.get_known_periods(branch_name=_ebn_c)
                                    )
                                    _ip_c = set(
                                        _h_c.get_input_periods(branch_name=_ebn_c)
                                    )
                                    _to_del_c = _kp_c - _ip_c
                                    if _to_del_c:
                                        delete_non_input_periods_preserving_inputs(
                                            _h_c,
                                            _to_del_c,
                                            _ip_c,
                                            branch_name=_ebn_c,
                                        )
                                except Exception:
                                    pass
                    fc_c = getattr(eval_sim, "_fast_cache", None)
                    if isinstance(fc_c, dict):
                        fc_c.clear()
                df_raw = eval_sim.calculate(
                    df_name, target_period, map_to=snap_v.entity.key
                )
                df_arr = np.asarray(df_raw)
                if df_arr.dtype.kind in "iuf":
                    return np.broadcast_to(df_arr > 0, shape)
                return np.broadcast_to(df_arr.astype(bool), shape)
        except Exception:
            return None
        return None

    from policyengine_us.tools.ltss_inputs import (
        delete_non_input_periods_preserving_inputs,
    )

    def _evict_derived_preserving_inputs():
        # Batch 4 R77 P2 #5: Never evict cached periods from parent/ancestor
        # branches when calculating on a child branch; only clear the active
        # simulation's own branch.
        for _pop_m in getattr(sim, "populations", {}).values():
            for _vn_m, _h_m in list(getattr(_pop_m, "_holders", {}).items()):
                if _vn_m in (snap_var_name, "medicaid_ltss_csra"):
                    continue
                try:
                    _kp_m = set(_h_m.get_known_periods(branch_name=branch_name))
                    _ip_m = set(_h_m.get_input_periods(branch_name=branch_name))
                    _to_del_m = _kp_m - _ip_m
                    if _to_del_m:
                        delete_non_input_periods_preserving_inputs(
                            _h_m,
                            _to_del_m,
                            _ip_m,
                            branch_name=branch_name,
                        )
                except Exception:
                    pass
        fc_m = getattr(sim, "_fast_cache", None)
        if isinstance(fc_m, dict):
            fc_m.clear()

    # Batch 4 R76 P2 #1: Check BEFORE evaluating `df_mask` whether a prior
    # mutating snapshot formula left stale derived caches on `snap_h` / `df_spec`.
    _pre_is_stale_mut = False
    if (
        df_spec is not None
        and snap_fn is not None
        and not snap_has_calc
        and snap_h is not None
        and target_period in snap_h.get_known_periods(branch_name=branch_name)
        and target_period not in snap_h.get_input_periods(branch_name=branch_name)
    ):
        _pre_inh_arr = snap_h.get_array(target_period, branch_name=branch_name)
        _pre_mut_runs = getattr(snap_h, "_ltss_mutated_periods", None)
        _pre_mut_entry = None
        if isinstance(_pre_mut_runs, dict) and _pre_mut_runs:
            _pre_cur_m = sim
            _pre_seen_m = set()
            while _pre_cur_m is not None:
                _pre_bn_m = getattr(_pre_cur_m, "branch_name", "default")
                if _pre_bn_m not in _pre_seen_m:
                    _pre_seen_m.add(_pre_bn_m)
                    _pre_cand_m = _pre_mut_runs.get((_pre_bn_m, target_period))
                    if _pre_cand_m is not None:
                        _pre_mut_entry = _pre_cand_m
                        break
                _pre_cur_m = getattr(_pre_cur_m, "parent_branch", None)
        if (
            _pre_inh_arr is not None
            and isinstance(_pre_mut_entry, tuple)
            and len(_pre_mut_entry) == 2
        ):
            _pm_fn_id, _pm_c32 = _pre_mut_entry
            if _pm_fn_id == id(snap_fn) and (
                _pm_c32 is None
                or np.array_equal(
                    np.broadcast_to(np.asarray(_pre_inh_arr, dtype=np.float32), shape),
                    np.broadcast_to(np.asarray(_pm_c32, dtype=np.float32), shape),
                    equal_nan=True,
                )
            ):
                _pre_is_stale_mut = True
    if _pre_is_stale_mut:
        _evict_derived_preserving_inputs()

    df_mask = _eval_df_mask(use_isolated_clone=_pre_is_stale_mut)
    need_calc_mask = (~has_same_month_snap) & (
        df_mask if df_mask is not None else np.ones(shape, dtype=bool)
    )
    if active_rows is not None:
        need_calc_mask = need_calc_mask & np.asarray(active_rows, dtype=bool)
    probe_cached_val = None
    probe_exact64 = None
    probe_returned_none = False
    if snap_fn is not None and not snap_has_calc and np.any(need_calc_mask):
        from policyengine_core.simulations.simulation import _untraced

        inputs_seq = getattr(sim, "_inputs_set", 0)
        probe_cache = (
            getattr(snap_h, "_ltss_probe_cache", None) if snap_h is not None else None
        )
        # Key by strong identity of the untraced ParameterNodeAtInstant so
        # tracing wrappers never miss the cache and Python GC can never recycle
        # an invalidated parameter snapshot's id() while the cache entry lives.
        cur_params_at = _untraced(sim.tax_benefit_system.parameters)(target_period)
        drop_gen = getattr(sim, "_ltss_drop_gen", 0)
        cache_key = (
            id(sim),
            branch_name,
            target_period,
            inputs_seq,
            drop_gen,
            id(snap_v),
            id(snap_fn),
        )
        cached_entry = (
            probe_cache.get(cache_key) if isinstance(probe_cache, dict) else None
        )
        if cached_entry is not None and snap_h is not None:
            (
                cached_was_none,
                cached_exact64,
                cached_wrote_in,
                cached_cache32,
                cached_params_at,
            ) = cached_entry
            if cached_was_none:
                still_valid = cached_params_at is cur_params_at
            else:
                if cached_wrote_in:
                    still_valid = (
                        cached_params_at is cur_params_at
                        and target_period
                        in snap_h.get_input_periods(branch_name=branch_name)
                    )
                elif cached_cache32 is None:
                    # Blacklisted / opt_out_cache=True finite probe: Core stored no
                    # holder array; reuse the exact probe result for this same
                    # (sim, branch, period, inputs_seq, drop_gen, snap_v, snap_fn).
                    still_valid = (
                        cached_params_at is cur_params_at
                        and target_period
                        not in snap_h.get_known_periods(branch_name=branch_name)
                    )
                else:
                    still_valid = (
                        cached_params_at is cur_params_at
                        and target_period
                        in snap_h.get_known_periods(branch_name=branch_name)
                    )
                    if still_valid:
                        cur_h_arr = snap_h.get_array(
                            target_period, branch_name=branch_name
                        )
                        if cur_h_arr is None or not np.array_equal(
                            np.asarray(cur_h_arr, dtype=np.float32),
                            cached_cache32,
                            equal_nan=True,
                        ):
                            still_valid = False
            if not still_valid:
                cached_entry = None
        _is_stale_mut_root = False
        if cached_entry is None and snap_h is not None:
            # Check holder-bound exact64 entry FIRST (copied on Holder.clone()
            # for both get_branch() forks and Simulation.clone(), completely
            # immune to later parent drops/recomputations, and handling sparse
            # target-month inputs for cached None-fallbacks).
            bound_map = getattr(snap_h, "_ltss_bound_exact64", None)
            if isinstance(bound_map, dict) and target_period in bound_map:
                b_entry = bound_map[target_period]
                if isinstance(b_entry, tuple) and len(b_entry) == 4:
                    b_was_none, b_exact64, b_f32, b_fn_id = b_entry
                    if b_fn_id == id(snap_fn):
                        cur_b_arr = snap_h.get_array(
                            target_period, branch_name=branch_name
                        )
                        if b_was_none:
                            b_match = (b_f32 is None and cur_b_arr is None) or (
                                b_f32 is not None
                                and cur_b_arr is not None
                                and np.array_equal(
                                    np.broadcast_to(
                                        np.asarray(cur_b_arr, dtype=np.float32), shape
                                    ),
                                    np.broadcast_to(
                                        np.asarray(b_f32, dtype=np.float32), shape
                                    ),
                                    equal_nan=True,
                                )
                            )
                            if b_match:
                                cached_entry = (
                                    True,
                                    None,
                                    False,
                                    None if b_f32 is None else b_f32.copy(),
                                    cur_params_at,
                                )
                        elif (
                            b_exact64 is not None
                            and b_f32 is not None
                            and cur_b_arr is not None
                            and np.array_equal(
                                np.broadcast_to(
                                    np.asarray(cur_b_arr, dtype=np.float32), shape
                                ),
                                np.broadcast_to(
                                    np.asarray(b_f32, dtype=np.float32), shape
                                ),
                                equal_nan=True,
                            )
                        ):
                            cached_entry = (
                                False,
                                b_exact64.copy(),
                                False,
                                b_f32.copy(),
                                cur_params_at,
                            )
        _is_stale_mut_root = False
        if cached_entry is None and snap_h is not None:
            if target_period in snap_h.get_known_periods(
                branch_name=branch_name
            ) and target_period not in snap_h.get_input_periods(
                branch_name=branch_name
            ):
                inherited_arr = snap_h.get_array(target_period, branch_name=branch_name)
                _mut_runs = getattr(snap_h, "_ltss_mutated_periods", None)
                _mut_entry = None
                if isinstance(_mut_runs, dict) and _mut_runs:
                    _cur_m = sim
                    _seen_m = set()
                    while _cur_m is not None:
                        _bn_m = getattr(_cur_m, "branch_name", "default")
                        if _bn_m not in _seen_m:
                            _seen_m.add(_bn_m)
                            _cand_m = _mut_runs.get((_bn_m, target_period))
                            if _cand_m is not None:
                                _mut_entry = _cand_m
                                break
                        _cur_m = getattr(_cur_m, "parent_branch", None)
                _is_stale_mut_root = False
                if (
                    inherited_arr is not None
                    and isinstance(_mut_entry, tuple)
                    and len(_mut_entry) == 2
                ):
                    _m_fn_id, _m_c32 = _mut_entry
                    if _m_fn_id == id(snap_fn) and (
                        _m_c32 is None
                        or np.array_equal(
                            np.broadcast_to(
                                np.asarray(inherited_arr, dtype=np.float32), shape
                            ),
                            np.broadcast_to(
                                np.asarray(_m_c32, dtype=np.float32), shape
                            ),
                            equal_nan=True,
                        )
                    ):
                        _is_stale_mut_root = True
                if inherited_arr is not None and not _is_stale_mut_root:
                    inherited_f32 = np.broadcast_to(
                        np.asarray(inherited_arr, dtype=np.float32), shape
                    )
                    # Walk the ancestor chain from nearest parent upward so a
                    # grandchild always inherits its child's recomputed exact64
                    # value (never a stale root value with the same float32),
                    # clone_system=True children reuse their parent's exact64
                    # without rerunning stateful formulas, and cached None
                    # fallbacks are preserved as probe_returned_none=True.
                    matched_anc_entry = None
                    if isinstance(probe_cache, dict):
                        anc_sim = getattr(sim, "parent_branch", None)
                        while anc_sim is not None:
                            anc_bn = getattr(anc_sim, "branch_name", "default")
                            anc_prefix = (
                                id(anc_sim),
                                anc_bn,
                                target_period,
                                getattr(anc_sim, "_inputs_set", 0),
                                getattr(anc_sim, "_ltss_drop_gen", 0),
                            )
                            cand = probe_cache.get(
                                anc_prefix + (id(snap_v), id(snap_fn))
                            )
                            if cand is None:
                                # clone_system=True clones snap_v while preserving snap_fn
                                for pk, pv in probe_cache.items():
                                    if (
                                        len(pk) == 7
                                        and pk[:5] == anc_prefix
                                        and pk[6] == id(snap_fn)
                                    ):
                                        cand = pv
                                        break
                            if cand is not None:
                                matched_anc_entry = cand
                                break
                            anc_sim = getattr(anc_sim, "parent_branch", None)
                    if matched_anc_entry is not None and matched_anc_entry[0]:
                        cached_entry = (
                            True,
                            None,
                            False,
                            inherited_f32.copy(),
                            cur_params_at,
                        )
                    else:
                        matched_exact64 = None
                        if (
                            matched_anc_entry is not None
                            and not matched_anc_entry[0]
                            and matched_anc_entry[3] is not None
                            and np.array_equal(
                                inherited_f32,
                                np.broadcast_to(
                                    np.asarray(matched_anc_entry[3], dtype=np.float32),
                                    shape,
                                ),
                                equal_nan=True,
                            )
                        ):
                            matched_exact64 = matched_anc_entry[1].copy()
                        if matched_exact64 is None:
                            matched_exact64 = _apply_precision_residual64(
                                person,
                                target_period,
                                inherited_arr,
                                snap_var_name,
                                parameters=parameters,
                            )
                        probe_exact64 = np.broadcast_to(
                            np.asarray(matched_exact64, dtype=np.float64), shape
                        ).copy()
                        snap_has_calc = True
                        cached_entry = (
                            False,
                            probe_exact64.copy(),
                            False,
                            inherited_f32.copy(),
                            cur_params_at,
                        )
        if cached_entry is not None:
            cached_was_none, cached_exact64, _, _, _ = cached_entry
            if cached_was_none:
                probe_returned_none = True
            else:
                probe_exact64 = cached_exact64.copy()
                snap_has_calc = True
        else:
            import inspect

            if _is_stale_mut_root and not _pre_is_stale_mut:
                _evict_derived_preserving_inputs()
                if df_spec is not None:
                    df_mask = _eval_df_mask(use_isolated_clone=True)
                    need_calc_mask = (~has_same_month_snap) & (
                        df_mask if df_mask is not None else np.ones(shape, dtype=bool)
                    )
                    if active_rows is not None:
                        need_calc_mask = need_calc_mask & np.asarray(
                            active_rows, dtype=bool
                        )

            pre_in_arr = (
                np.array(
                    snap_h.get_array(target_period, branch_name=branch_name),
                    copy=True,
                )
                if snap_h is not None
                and target_period in snap_h.get_input_periods(branch_name=branch_name)
                and snap_h.get_array(target_period, branch_name=branch_name) is not None
                else None
            )
            _mk_var_name = (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
                "_explicit_marker"
            )
            _mk_h_probe = (
                person.get_holder(_mk_var_name)
                if sim is not None and _mk_var_name in sim.tax_benefit_system.variables
                else None
            )
            pre_mk_arr = (
                np.array(
                    _mk_h_probe.get_array(target_period, branch_name=branch_name),
                    dtype=bool,
                    copy=True,
                )
                if _mk_h_probe is not None
                and target_period
                in _mk_h_probe.get_known_periods(branch_name=branch_name)
                and _mk_h_probe.get_array(target_period, branch_name=branch_name)
                is not None
                else None
            )
            pre_seq = getattr(sim, "_inputs_set", 0)
            pre_drop_gen = getattr(sim, "_ltss_drop_gen", 0)
            n_args = len(inspect.signature(snap_fn).parameters)
            probe_errored = False
            try:
                probe_val = (
                    snap_fn(person, target_period)
                    if n_args == 2
                    else snap_fn(person, target_period, parameters)
                )
            except Exception:
                probe_val = None
                probe_errored = True
            post_seq = getattr(sim, "_inputs_set", 0)
            post_drop_gen = getattr(sim, "_ltss_drop_gen", 0)
            probe_mutated = (post_seq != pre_seq) or (post_drop_gen != pre_drop_gen)
            wrote_same_period_input_pre = False
            if (
                probe_mutated
                and not probe_errored
                and snap_h is not None
                and target_period in snap_h.get_input_periods(branch_name=branch_name)
            ):
                _post_chk = snap_h.get_array(target_period, branch_name=branch_name)
                _post_mk_chk = (
                    np.asarray(
                        _mk_h_probe.get_array(target_period, branch_name=branch_name),
                        dtype=bool,
                    )
                    if _mk_h_probe is not None
                    and target_period
                    in _mk_h_probe.get_known_periods(branch_name=branch_name)
                    and _mk_h_probe.get_array(target_period, branch_name=branch_name)
                    is not None
                    else None
                )
                _mk_changed_pre = (_post_mk_chk is not None) != (
                    pre_mk_arr is not None
                ) or (
                    _post_mk_chk is not None
                    and pre_mk_arr is not None
                    and not np.array_equal(pre_mk_arr, _post_mk_chk)
                )
                if _post_chk is not None and (
                    pre_in_arr is None
                    or not np.array_equal(pre_in_arr, _post_chk)
                    or _mk_changed_pre
                ):
                    wrote_same_period_input_pre = True
            did_probe_mutate = probe_mutated
            if did_probe_mutate:
                _evict_derived_preserving_inputs()
                post_seq = getattr(sim, "_inputs_set", 0)
                post_drop_gen = getattr(sim, "_ltss_drop_gen", 0)
            if probe_mutated and not probe_errored and not wrote_same_period_input_pre:
                retry_pre_seq = post_seq
                retry_pre_drop = post_drop_gen
                try:
                    if getattr(sim, "parent_branch", None) is not None and hasattr(
                        sim, "clone"
                    ):
                        # Batch 4 R78 P2 #1: Child branches still inherit
                        # ancestor derived caches even after clearing local
                        # derived entries. Re-evaluate the post-mutation
                        # snapshot on a detached clone with all derived arrays
                        # cleared so it reads the mutated source input instead
                        # of stale parent data.
                        try:
                            _r_clone = sim.clone(clone_tax_benefit_system=False)
                        except TypeError:
                            _r_clone = sim.clone()
                        _r_bns = {
                            getattr(_r_clone, "branch_name", "default"),
                            branch_name,
                            "default",
                        }
                        _r_anc = sim
                        while _r_anc is not None:
                            _r_bns.add(getattr(_r_anc, "branch_name", "default"))
                            _r_anc = getattr(_r_anc, "parent_branch", None)
                        for _r_pop in getattr(_r_clone, "populations", {}).values():
                            for _r_vn, _r_h in getattr(_r_pop, "_holders", {}).items():
                                if _r_vn in (snap_var_name, "medicaid_ltss_csra"):
                                    continue
                                _r_h_bns = set(_r_bns)
                                _r_ms = getattr(_r_h, "_memory_storage", None)
                                _r_ms_arr = getattr(_r_ms, "_arrays", None)
                                if isinstance(_r_ms_arr, dict):
                                    for _r_k in _r_ms_arr.keys():
                                        if isinstance(_r_k, tuple) and len(_r_k) >= 2:
                                            _r_h_bns.add(_r_k[1])
                                        elif isinstance(_r_k, str):
                                            _r_h_bns.add(_r_k)
                                for _r_bn in _r_h_bns:
                                    try:
                                        _r_kp = set(
                                            _r_h.get_known_periods(branch_name=_r_bn)
                                        )
                                        _r_ip = set(
                                            _r_h.get_input_periods(branch_name=_r_bn)
                                        )
                                        _r_del = _r_kp - _r_ip
                                        if _r_del:
                                            delete_non_input_periods_preserving_inputs(
                                                _r_h,
                                                _r_del,
                                                _r_ip,
                                                branch_name=_r_bn,
                                            )
                                    except Exception:
                                        pass
                                if hasattr(_r_h, "_ltss_formula_none_state"):
                                    _r_h._ltss_formula_none_state = {}
                        _r_fc = getattr(_r_clone, "_fast_cache", None)
                        if isinstance(_r_fc, dict):
                            _r_fc.clear()
                        _r_person = _r_clone.populations[person.entity.key]
                        _r_params = _r_clone.tax_benefit_system.parameters
                        probe_val = (
                            snap_fn(_r_person, target_period)
                            if n_args == 2
                            else snap_fn(_r_person, target_period, _r_params)
                        )
                    else:
                        probe_val = (
                            snap_fn(person, target_period)
                            if n_args == 2
                            else snap_fn(person, target_period, parameters)
                        )
                except Exception:
                    probe_val = None
                    probe_errored = True
                post_seq = getattr(sim, "_inputs_set", 0)
                post_drop_gen = getattr(sim, "_ltss_drop_gen", 0)
                probe_mutated = (post_seq != retry_pre_seq) or (
                    post_drop_gen != retry_pre_drop
                )
                if probe_mutated:
                    _evict_derived_preserving_inputs()
                    post_seq = getattr(sim, "_inputs_set", 0)
                    post_drop_gen = getattr(sim, "_ltss_drop_gen", 0)
            if (did_probe_mutate or _is_stale_mut_root) and df_spec is not None:
                df_mask = _eval_df_mask(
                    use_isolated_clone=(_is_stale_mut_root or _pre_is_stale_mut)
                )
                need_calc_mask = (~has_same_month_snap) & (
                    df_mask if df_mask is not None else np.ones(shape, dtype=bool)
                )
                if active_rows is not None:
                    need_calc_mask = need_calc_mask & np.asarray(
                        active_rows, dtype=bool
                    )
            if snap_h is not None:
                _mut_clr = getattr(snap_h, "_ltss_mutated_periods", None)
                if isinstance(_mut_clr, dict):
                    _mut_clr.pop((branch_name, target_period), None)
            post_params_at = _untraced(sim.tax_benefit_system.parameters)(target_period)
            if snap_h is not None and not isinstance(
                getattr(snap_h, "_ltss_probe_cache", None), dict
            ):
                snap_h._ltss_probe_cache = {}
            if probe_errored:
                snap_has_calc = True
            elif probe_val is not None:
                snap_has_calc = True
                probe_exact64 = np.broadcast_to(
                    np.asarray(probe_val, dtype=np.float64), shape
                ).copy()
                if df_mask is not None:
                    probe_exact64 = np.where(
                        df_mask, probe_exact64, float(snap_default)
                    )
                wrote_same_period_input = False
                if snap_h is not None and target_period in snap_h.get_input_periods(
                    branch_name=branch_name
                ):
                    post_in_raw = snap_h.get_array(
                        target_period, branch_name=branch_name
                    )
                    post_mk_raw = (
                        np.broadcast_to(
                            np.asarray(
                                _mk_h_probe.get_array(
                                    target_period, branch_name=branch_name
                                ),
                                dtype=bool,
                            ),
                            shape,
                        )
                        if _mk_h_probe is not None
                        and target_period
                        in _mk_h_probe.get_known_periods(branch_name=branch_name)
                        and _mk_h_probe.get_array(
                            target_period, branch_name=branch_name
                        )
                        is not None
                        else None
                    )
                    pre_mk_b = (
                        np.broadcast_to(pre_mk_arr, shape)
                        if pre_mk_arr is not None
                        else None
                    )
                    mk_changed_post = (post_mk_raw is not None) != (
                        pre_mk_b is not None
                    ) or (
                        post_mk_raw is not None
                        and pre_mk_b is not None
                        and not np.array_equal(pre_mk_b, post_mk_raw)
                    )
                    if post_in_raw is not None and (
                        pre_in_arr is None
                        or not np.array_equal(pre_in_arr, post_in_raw)
                        or mk_changed_post
                    ):
                        wrote_same_period_input = True
                        post_in32 = np.broadcast_to(
                            np.asarray(post_in_raw, dtype=np.float32), shape
                        )
                        _post_a64 = post_in32.astype(np.float64)
                        _post_r2 = np.round(_post_a64, 2)
                        _post_hulp = 0.5 * np.spacing(np.abs(post_in32)).astype(
                            np.float64
                        )
                        post_in64 = np.where(
                            (_post_hulp < 0.005)
                            & (np.abs(_post_a64 - _post_r2) <= _post_hulp * 1.01),
                            _post_r2,
                            _post_a64,
                        )
                        if (
                            sim is not None
                            and "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
                            in sim.tax_benefit_system.variables
                        ):
                            _post_res_h = person.get_holder(
                                "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
                            )
                            if (
                                _post_res_h is not None
                                and target_period
                                in _post_res_h.get_known_periods(
                                    branch_name=branch_name
                                )
                            ):
                                _post_res = np.broadcast_to(
                                    np.asarray(
                                        _post_res_h.get_array(
                                            target_period, branch_name=branch_name
                                        ),
                                        dtype=np.float64,
                                    ),
                                    shape,
                                )
                                post_in64 = np.where(
                                    _post_res != 0.0,
                                    _post_a64 + _post_res,
                                    post_in64,
                                )
                        if pre_in_arr is None:
                            probe_exact64 = post_in64
                        else:
                            pre_in32 = np.broadcast_to(
                                np.asarray(pre_in_arr, dtype=np.float32), shape
                            )
                            row_changed = post_in32 != pre_in32
                            if mk_changed_post:
                                if post_mk_raw is not None and pre_mk_b is not None:
                                    row_changed = row_changed | (
                                        post_mk_raw != pre_mk_b
                                    )
                                elif post_mk_raw is not None:
                                    row_changed = row_changed | post_mk_raw
                                else:
                                    row_changed = np.ones(shape, dtype=bool)
                            probe_exact64 = np.where(
                                row_changed, post_in64, probe_exact64
                            )
                        if mk_changed_post:
                            _scan_snap_periods([target_period])
                probe_arr32 = probe_exact64.astype(np.float32)
                cache_arr32 = (
                    np.where(
                        has_same_month_snap | df_mask,
                        probe_arr32,
                        np.float32(snap_v.default_value),
                    )
                    if df_mask is not None
                    else probe_arr32
                )
                if snap_h is not None and not (
                    probe_mutated and not wrote_same_period_input
                ):
                    if not wrote_same_period_input:
                        try:
                            snap_h.put_in_cache(
                                cache_arr32,
                                target_period,
                                branch_name=branch_name,
                                derived=True,
                            )
                        except TypeError:
                            try:
                                snap_h.put_in_cache(
                                    cache_arr32,
                                    target_period,
                                    branch_name=branch_name,
                                )
                            except Exception:
                                pass
                        except Exception:
                            pass
                    # Record the array Core actually retained in the holder (e.g.
                    # preserving a sparse explicit same-month input) so the next
                    # consumer validates against what is actually stored.
                    actual_h_arr = snap_h.get_array(
                        target_period, branch_name=branch_name
                    )
                    stored_cache32 = (
                        np.array(actual_h_arr, dtype=np.float32, copy=True)
                        if actual_h_arr is not None
                        else None
                    )
                    snap_h._ltss_probe_cache[
                        (
                            id(sim),
                            branch_name,
                            target_period,
                            post_seq,
                            getattr(sim, "_ltss_drop_gen", 0),
                            id(snap_v),
                            id(snap_fn),
                        )
                    ] = (
                        False,
                        probe_exact64.copy(),
                        wrote_same_period_input,
                        stored_cache32,
                        post_params_at,
                    )
                    if stored_cache32 is not None and not wrote_same_period_input:
                        b_map_s = getattr(snap_h, "_ltss_bound_exact64", None)
                        if not isinstance(b_map_s, dict):
                            b_map_s = {}
                            snap_h._ltss_bound_exact64 = b_map_s
                        b_map_s[target_period] = (
                            False,
                            probe_exact64.copy(),
                            stored_cache32.copy(),
                            id(snap_fn),
                        )
                        s_map_s = getattr(snap_h, "_ltss_bound_seq", None)
                        if not isinstance(s_map_s, dict):
                            s_map_s = {}
                            snap_h._ltss_bound_seq = s_map_s
                        try:
                            from policyengine_core.data_storage.store_history import (
                                next_sequence_number,
                            )

                            _probe_done_seq = next_sequence_number()
                        except Exception:
                            _probe_done_seq = None
                        _sh_s = (
                            sim._get_store_history()
                            if hasattr(sim, "_get_store_history")
                            else getattr(sim, "_store_history", None)
                        )
                        s_map_s[target_period] = (
                            id(_sh_s) if _sh_s is not None else None,
                            _probe_done_seq,
                        )
                probe_cached_val = probe_arr32
            elif snap_h is not None:
                probe_returned_none = True
                # A side-effecting None-returning reform may have inserted or
                # overwritten snapshot inputs during the probe. Re-rank all
                # eligible periods for unlocked rows while locking pre-probe
                # exact-span rows.
                can_auto_carry_post = (
                    bool(
                        getattr(
                            sim.tax_benefit_system,
                            "auto_carry_over_input_variables",
                            True,
                        )
                    )
                    and getattr(snap_v, "calculate_output", None) is None
                )
                all_raw_post_sps = [
                    sp
                    for sp in snap_h.get_input_periods(branch_name=branch_name)
                    if sp.start <= target_period.start
                ]
                all_post_sps = [
                    sp
                    for sp in all_raw_post_sps
                    if sp == target_period
                    or (exact_span_period is not None and sp == exact_span_period)
                    or can_auto_carry_post
                    or (
                        snap_has_up
                        and sp.unit == snap_def_p
                        and sp.start < target_period.start
                    )
                ]
                if all_post_sps:
                    pre_same_lock = has_same_month_snap.copy()
                    resolved_snap = np.where(pre_same_lock, resolved_snap, snap_default)
                    has_snap_row = pre_same_lock.copy()
                    has_same_month_snap = pre_same_lock.copy()
                    has_nonzero_snap_row = pre_same_lock & has_nonzero_snap_row
                    all_post_sps.sort(
                        key=lambda sp: (
                            3
                            if (
                                exact_span_period is not None
                                and sp == exact_span_period
                            )
                            else (
                                2
                                if sp == target_period
                                else (1 if _is_uprate_cand(sp) else 0)
                            ),
                            _core_latest_input_key(sp, snap_def_p),
                        )
                    )
                    _scan_snap_periods(all_post_sps, lock_mask=pre_same_lock)
                wrote_same_in_none = target_period in snap_h.get_input_periods(
                    branch_name=branch_name
                )
                if not wrote_same_in_none:
                    # Publish Core's exact uprating / carry-over fallback (NOT
                    # cross-period stitched resolved_snap), honoring uprating
                    # first and calculate_output exclusion second, so non-Batch-4
                    # states like TX see identical values regardless of call order.
                    earlier_up_sps = (
                        [
                            sp
                            for sp in all_raw_post_sps
                            if sp.unit == snap_def_p and sp.start < target_period.start
                        ]
                        if snap_has_up
                        else []
                    )
                    fb_from_input = False
                    if earlier_up_sps:
                        core_up_sp = max(
                            earlier_up_sps,
                            key=lambda sp: _core_latest_input_key(sp, snap_def_p),
                        )
                        core_up_raw = snap_h.get_array(
                            core_up_sp, branch_name=branch_name
                        )
                        if core_up_raw is not None:
                            up_f_fb, _ = _core_uprating_factor(
                                sim, snap_v, core_up_sp, target_period
                            )
                            fb_cache32 = (
                                np.broadcast_to(
                                    np.asarray(core_up_raw, dtype=np.float32), shape
                                )
                                * up_f_fb
                            ).astype(np.float32)
                            fb_from_input = True
                        else:
                            fb_cache32 = np.full(
                                shape, np.float32(snap_v.default_value)
                            )
                    elif all_raw_post_sps and can_auto_carry_post:
                        core_latest_sp = max(
                            all_raw_post_sps,
                            key=lambda sp: _core_latest_input_key(sp, snap_def_p),
                        )
                        core_latest_raw = snap_h.get_array(
                            core_latest_sp, branch_name=branch_name
                        )
                        if core_latest_raw is not None:
                            fb_cache32 = np.broadcast_to(
                                np.asarray(core_latest_raw, dtype=np.float32), shape
                            ).copy()
                            fb_from_input = True
                        else:
                            fb_cache32 = np.full(
                                shape, np.float32(snap_v.default_value)
                            )
                    else:
                        fb_cache32 = np.full(shape, np.float32(snap_v.default_value))
                    if df_mask is not None:
                        fb_cache32 = np.where(
                            has_same_month_snap | df_mask,
                            fb_cache32,
                            np.float32(snap_v.default_value),
                        )
                    # Match Core's _uncached_fallback rule: when no input
                    # existed to uprate or carry over and cross-period fallback
                    # is active on the root simulation, leave the bare default
                    # uncached so a subsequent earlier-period set_input takes
                    # effect.
                    cross_period_fb = snap_has_up or can_auto_carry_post
                    leave_uncached = (
                        (not fb_from_input)
                        and cross_period_fb
                        and getattr(sim, "parent_branch", None) is None
                    )
                    if not leave_uncached and not probe_mutated:
                        try:
                            snap_h.put_in_cache(
                                fb_cache32,
                                target_period,
                                branch_name=branch_name,
                                derived=True,
                            )
                        except TypeError:
                            try:
                                snap_h.put_in_cache(
                                    fb_cache32,
                                    target_period,
                                    branch_name=branch_name,
                                )
                            except Exception:
                                pass
                        except Exception:
                            pass
                actual_fb_arr = snap_h.get_array(target_period, branch_name=branch_name)
                stored_fb32 = (
                    np.array(actual_fb_arr, dtype=np.float32, copy=True)
                    if actual_fb_arr is not None
                    else (
                        np.array(fb_cache32, dtype=np.float32, copy=True)
                        if not wrote_same_in_none
                        else None
                    )
                )
                if not probe_mutated:
                    snap_h._ltss_probe_cache[
                        (
                            id(sim),
                            branch_name,
                            target_period,
                            post_seq,
                            getattr(sim, "_ltss_drop_gen", 0),
                            id(snap_v),
                            id(snap_fn),
                        )
                    ] = (
                        True,
                        None,
                        wrote_same_in_none,
                        stored_fb32,
                        post_params_at,
                    )
                    b_map_n = getattr(snap_h, "_ltss_bound_exact64", None)
                    if not isinstance(b_map_n, dict):
                        b_map_n = {}
                        snap_h._ltss_bound_exact64 = b_map_n
                    b_map_n[target_period] = (
                        True,
                        None,
                        None if stored_fb32 is None else stored_fb32.copy(),
                        id(snap_fn),
                    )
    if snap_has_calc:
        if np.any(need_calc_mask):
            if probe_exact64 is not None:
                calc_arr = probe_exact64
            else:
                raw = (
                    probe_cached_val
                    if probe_cached_val is not None
                    else person(snap_var_name, target_period)
                )
                calc_arr = _apply_precision_residual64(
                    person, target_period, raw, snap_var_name, parameters=parameters
                )
        else:
            calc_arr = np.full(shape, snap_default, dtype=np.float64)
        return np.where(has_same_month_snap, resolved_snap, calc_arr)
    need_fb = (~has_snap_row) & (
        df_mask if df_mask is not None else np.ones(shape, dtype=bool)
    )
    if active_rows is not None:
        need_fb = need_fb & np.asarray(active_rows, dtype=bool)
    if fallback_arr is not None:
        raw_fallback = fallback_arr
    elif probe_returned_none:
        raw_fallback = np.full(shape, snap_default, dtype=np.float64)
    elif np.any(need_fb):
        raw_fallback = _apply_precision_residual64(
            person,
            target_period,
            person(snap_var_name, target_period),
            snap_var_name,
            parameters=parameters,
        )
    else:
        raw_fallback = np.full(shape, snap_default, dtype=np.float64)
    out_snap = np.where(has_snap_row, resolved_snap, raw_fallback)
    if df_mask is not None:
        # Both Core 3.40 and 3.42 return an explicit same-month input before
        # evaluating defined_for; apply defined_for only to carried/fallback rows.
        out_snap = np.where(has_same_month_snap | df_mask, out_snap, snap_default)
    return out_snap


def _resolve_row_carried_pre_1989_flag(person, period, var_name):
    """Read a monthly pre-Sept-30-1989 institutionalization flag per row without
    letting another household's explicit entry at ``period`` pad omitted rows
    with ``False`` and erase their prior carried-over ``True`` value."""
    cur_val = np.asarray(person(var_name, period), dtype=bool)
    sim = getattr(person, "simulation", None)
    if sim is None:
        return cur_val
    bn = getattr(sim, "branch_name", "default")
    var_obj = sim.tax_benefit_system.variables.get(var_name)
    if var_obj is not None and (
        var_obj.get_formula(period) is not None
        or bool(getattr(var_obj, "adds", None))
        or bool(getattr(var_obj, "subtracts", None))
    ):
        return cur_val
    h = person.get_holder(var_name)
    if h is None:
        return cur_val
    in_ps = list(h.get_input_periods(branch_name=bn))
    in_ps_le = sorted(
        [p_in for p_in in in_ps if p_in.start <= period.start],
        key=lambda p_item: (p_item.start, p_item.stop),
        reverse=True,
    )
    if not in_ps_le:
        return cur_val
    vis_bns = {bn}
    cur_s = sim
    seen_s = set()
    snap_tuple = None
    axis_masks_map = None
    sit = None
    def_p_str = ""
    while cur_s is not None and id(cur_s) not in seen_s:
        seen_s.add(id(cur_s))
        vis_bns.add(getattr(cur_s, "branch_name", "default"))
        if not def_p_str:
            def_p_str = str(getattr(cur_s, "_ltss_builder_default_period", "") or "")
        if snap_tuple is None:
            cand_snap = getattr(cur_s, "_ltss_builder_pre1989_snap", None)
            if isinstance(cand_snap, tuple) and len(cand_snap) == 2:
                snap_tuple = cand_snap
        if axis_masks_map is None:
            cand_am = getattr(cur_s, "_ltss_builder_pre1989_axis_masks", None)
            if isinstance(cand_am, dict):
                axis_masks_map = cand_am
        if sit is None:
            cand_s = getattr(cur_s, "situation_input", None)
            if isinstance(cand_s, dict) and isinstance(cand_s.get("people"), dict):
                sit = cand_s
        cur_s = getattr(cur_s, "parent_branch", None) or getattr(
            cur_s, "default_branch", None
        )
    recorded_set = getattr(h, "_ltss_set_inputs", None) or ()
    recorded_ps = {
        b_p[1]
        for b_p in recorded_set
        if isinstance(b_p, tuple) and len(b_p) >= 2 and b_p[0] in vis_bns
    }
    if snap_tuple is not None:
        pids = list(snap_tuple[0])
        snap_map = snap_tuple[1]
    elif sit is not None:
        pids = list(sit["people"].keys())
        snap_map = None
    else:
        return cur_val
    if not pids or (person.count % len(pids)) != 0:
        return cur_val
    rep = person.count // len(pids)

    def _row_explicit_at(p_obj):
        if p_obj in recorded_ps:
            return np.ones(person.count, dtype=bool)
        ps = str(p_obj)
        ys = str(p_obj.start.year)
        ys_int = p_obj.start.year
        flags = []
        for pid in pids:
            if snap_map is not None:
                vspec = snap_map.get(pid, {}).get(var_name)
                if isinstance(vspec, frozenset):
                    flags.append(ps in vspec or (p_obj.unit == "year" and ys in vspec))
                elif vspec is True:
                    flags.append(not def_p_str or def_p_str == ps or def_p_str == ys)
                else:
                    flags.append(False)
            else:
                pdata = sit["people"].get(pid)
                vmap = pdata.get(var_name) if isinstance(pdata, dict) else None
                if isinstance(vmap, dict):
                    flags.append(
                        vmap.get(ps) is not None
                        or (
                            p_obj.unit == "year"
                            and (
                                vmap.get(ys) is not None or vmap.get(ys_int) is not None
                            )
                        )
                    )
                elif vmap is not None:
                    flags.append(not def_p_str or def_p_str == ps or def_p_str == ys)
                else:
                    flags.append(False)
        base_m = np.asarray(flags, dtype=bool)
        # Core tiles people across axis cells ([p0, p1, p0, p1]), never repeats.
        full_m = np.tile(base_m, rep) if rep > 1 else base_m.copy()
        _has_axis_entry = False
        if axis_masks_map:
            for _am_k in (
                (var_name, ps),
                (var_name, ys) if p_obj.unit == "year" else None,
                (var_name, None),
            ):
                if _am_k is None:
                    continue
                _am_v = axis_masks_map.get(_am_k)
                if _am_v is not None and len(_am_v) == person.count:
                    _has_axis_entry = True
                    full_m = full_m | np.asarray(_am_v, dtype=bool)
        # If Core stored an input array at p_obj yet NO person had a non-null
        # build-time entry at p_obj (e.g. post-build set_input), treat p_obj as
        # explicit for all rows rather than ignoring it. An explicit axis entry
        # whose slice is empty (e.g. out-of-range index) is NOT a post-build
        # set_input and must remain False for all rows.
        if not np.any(full_m) and not _has_axis_entry:
            return np.ones(person.count, dtype=bool)
        return full_m

    resolved = np.zeros(person.count, dtype=bool)
    needs = np.ones(person.count, dtype=bool)
    any_explicit = False
    for p_in in in_ps_le:
        if not np.any(needs):
            break
        p_exp = _row_explicit_at(p_in)
        if np.any(p_exp):
            any_explicit = True
        hit = needs & p_exp
        if np.any(hit):
            p_arr = h.get_array(p_in, branch_name=bn)
            if p_arr is not None:
                resolved = np.where(hit, np.asarray(p_arr, dtype=bool), resolved)
                needs = needs & (~hit)
    if not any_explicit:
        return cur_val
    return resolved


def _read_optional_snapshot_cents(person, period):
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents import (
        medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents as _StockSnapCents,
    )

    var_name = (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    )
    sim = getattr(person, "simulation", None)
    if sim is not None:
        var = sim.tax_benefit_system.variables.get(var_name)
        formula = var.get_formula(period) if var is not None else None
        has_custom_calc = var is not None and (
            (
                formula is not None
                and getattr(formula, "__code__", None)
                != getattr(_StockSnapCents.formula, "__code__", None)
            )
            or bool(getattr(var, "adds", None))
            or bool(getattr(var, "subtracts", None))
            or getattr(var, "defined_for", None) is not None
        )
        if not has_custom_calc:
            holder = sim.get_holder(var_name)
            if not holder.get_known_periods():
                return np.full(person.count, -1, dtype=np.int64)
    return np.asarray(person(var_name, period), dtype=np.int64)


def _compute_batch4_csra_exact64(person, period, parameters):
    from policyengine_core.errors import ParameterNotFoundError

    p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
    state = person.household("state_code", period)
    states = state.possible_values
    arizona = state == states.AZ
    tennessee = state == states.TN
    new_mexico = state == states.NM
    batch4_preserve = arizona | tennessee | new_mexico
    has_cs = person("medicaid_ltss_has_community_spouse", period)
    is_initial = person("medicaid_ltss_is_initial_eligibility_determination", period)
    nm_has_prior, nm_prior64 = _resolve_nm_prior_award_exact64(
        person, period, parameters
    )
    az_pre_1989 = arizona & _resolve_row_carried_pre_1989_flag(
        person, period, "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    )
    nm_pre_1989 = new_mexico & _resolve_row_carried_pre_1989_flag(
        person, period, "nm_medicaid_ltss_pre_sept_30_1989_institutionalization"
    )
    has_prior_override = new_mexico & nm_has_prior
    n_people = len(state)
    selected_ord = np.full(n_people, -1, dtype=np.int64)
    preserved_hist = np.zeros(n_people, dtype=np.float64)
    if np.any(
        batch4_preserve
        & has_cs
        & (~nm_pre_1989)
        & (~az_pre_1989)
        & (~is_initial)
        & (~has_prior_override)
    ):
        sim = getattr(person, "simulation", None)
        if sim is not None:
            branch_name = getattr(sim, "branch_name", "default")
            init_var_name = "medicaid_ltss_is_initial_eligibility_determination"
            # Register a derived-period dependency so setting a previously
            # absent prior determination month on a branch invalidates
            # cached medicaid_ltss_csra results.
            _sh = getattr(sim, "_store_history", None)
            if _sh is not None:
                from policyengine_core.data_storage.store_history import (
                    next_sequence_number,
                )

                _sh.record_derived(init_var_name, next_sequence_number())
            init_h = person.get_holder(init_var_name)
            marker_h = person.get_holder(
                "nm_medicaid_ltss_explicit_initial_determination"
            )
            if init_h is not None:
                cur_ord = (
                    period.start.year * 10000
                    + period.start.month * 100
                    + period.start.day
                )
                first_stored = getattr(_sh, "_first_stored", {})
                seq_map = getattr(
                    getattr(init_h, "_memory_storage", None),
                    "_sequence_numbers",
                    {},
                )
                ancestor_branches = []
                cur_sim = sim
                while cur_sim is not None:
                    b_n = getattr(cur_sim, "branch_name", "default")
                    if b_n != "default":
                        ancestor_branches.append(b_n)
                    cur_sim = getattr(cur_sim, "parent_branch", None)
                # Scan prior determinations newest-first so an applicant whose
                # newer determination settles their award never evaluates an
                # older superseded determination (e.g. a raising earlier formula).
                hist_eligible_base = (
                    batch4_preserve
                    & has_cs
                    & (~nm_pre_1989)
                    & (~az_pre_1989)
                    & (~is_initial)
                    & (~has_prior_override)
                )
                for p_in in sorted(
                    init_h.get_input_periods(branch_name=branch_name),
                    key=lambda p_item: (
                        p_item.start.year * 10000
                        + p_item.start.month * 100
                        + p_item.start.day,
                        p_item.stop.year * 10000
                        + p_item.stop.month * 100
                        + p_item.stop.day,
                        str(p_item),
                    ),
                    reverse=True,
                ):
                    if not np.any(hist_eligible_base & (selected_ord < 0)):
                        break
                    p_ord = (
                        p_in.start.year * 10000
                        + p_in.start.month * 100
                        + p_in.start.day
                    )
                    if p_ord >= cur_ord:
                        continue
                    arr = init_h.get_array(p_in, branch_name=branch_name)
                    if arr is None:
                        continue
                    was_init = np.asarray(arr, dtype=bool)
                    has_ancestor_branch_write = any(
                        init_h._get_array_from_storage(p_in, b_n) is not None
                        for b_n in ancestor_branches
                    )
                    recorded_set = getattr(init_h, "_ltss_set_inputs", None)
                    has_recorded_write = bool(
                        recorded_set
                        and any(
                            (b_n, p_in) in recorded_set
                            for b_n in (*ancestor_branches, "default")
                        )
                    )
                    cur_seq = seq_map.get(f"{branch_name}:{p_in}")
                    first_seq = first_stored.get(init_var_name, {}).get(p_in)
                    is_branch_or_overwrite = (
                        has_ancestor_branch_write
                        or has_recorded_write
                        or (
                            cur_seq is not None
                            and first_seq is not None
                            and cur_seq > first_seq
                        )
                    )
                    marker_arr = (
                        marker_h.get_array(p_in, branch_name=branch_name)
                        if marker_h is not None
                        else None
                    )
                    if is_branch_or_overwrite or marker_arr is None:
                        valid_init = was_init
                    else:
                        # marker == 0 identifies omitted periods padded
                        # with default True; marker in {1, -1} marks
                        # explicit entries (including False entries later
                        # swept to True by a timing axis).
                        valid_init = was_init & (
                            np.asarray(marker_arr, dtype=np.int64) != 0
                        )
                    newer = hist_eligible_base & valid_init & (selected_ord < 0)
                    if np.any(newer):
                        # MCCA spousal impoverishment CSRA rules took effect for
                        # continuous institutionalization beginning on or after
                        # September 30, 1989 (42 USC 1396r-5(c)(1)(A);
                        # 8.281.500.15(A)-(B) NMAC). Monthly periods before
                        # September 1989 (p_ord < 19890901) are unambiguously
                        # pre-MCCA; September 1989 (1989-09) contains Sept. 30,
                        # 1989 and stays in the modern regime unless flagged via
                        # nm_medicaid_ltss_pre_sept_30_1989_institutionalization.
                        if p_ord < 19890901:
                            init_val = np.zeros(n_people, dtype=np.float64)
                        else:
                            try:
                                p_init_param_date = (
                                    "1989-09-30" if p_ord == 19890901 else p_in.start
                                )
                                p_init_fin = parameters(
                                    p_init_param_date
                                ).gov.hhs.medicaid.eligibility.long_term_care.financial
                                p_init_csra = p_init_fin.federal.csra
                                # Resolve snapshot strictly as of the opening month
                                # of p_in (never pulling a future snapshot backward
                                # and avoiding Core multi-month whole-month ValueError).
                                snap_eval_p = (
                                    p_in.first_month
                                    if (p_in.unit != "month" or p_in.size != 1)
                                    else p_in
                                )
                                snap_for_init = _resolve_snapshot_exact64(
                                    person,
                                    snap_eval_p,
                                    parameters,
                                    fallback_arr=None,
                                    exact_span_period=p_in,
                                    active_rows=newer,
                                )
                                init_min = np.where(
                                    state == states.NM,
                                    max(
                                        float(p_init_csra.minimum),
                                        float(p_init_fin.nm.csra.state_minimum),
                                    ),
                                    float(p_init_csra.minimum),
                                )
                                init_val = np.minimum(
                                    np.maximum(
                                        snap_for_init
                                        * float(p_init_csra.snapshot_share),
                                        init_min,
                                    ),
                                    float(p_init_csra.maximum),
                                )
                            except ParameterNotFoundError:
                                init_val = np.zeros(n_people, dtype=np.float64)
                        preserved_hist = np.where(newer, init_val, preserved_hist)
                        selected_ord = np.where(newer, p_ord, selected_ord)
    settled_by_history = selected_ord >= 0
    needs_cur_snap = (
        batch4_preserve
        & has_cs
        & (~nm_pre_1989)
        & (~az_pre_1989)
        & ~(has_prior_override & (~is_initial))
        & (~settled_by_history)
    )
    if np.any(needs_cur_snap):
        snap_arr = _resolve_snapshot_exact64(
            person,
            period,
            parameters,
            fallback_arr=None,
            active_rows=needs_cur_snap,
        )
        snap_cents = _read_optional_snapshot_cents(person, period)
        snap_arr = np.where(
            snap_cents >= 0, snap_cents.astype(np.float64) / 100.0, snap_arr
        )
    else:
        snap_arr = np.zeros(n_people, dtype=np.float64)
    modern64 = np.minimum(
        np.maximum(
            snap_arr * float(p.federal.csra.snapshot_share),
            float(p.federal.csra.minimum),
        ),
        float(p.federal.csra.maximum),
    )
    batch4_allowance = np.where(
        has_prior_override & (~is_initial),
        nm_prior64,
        np.where(settled_by_history, preserved_hist, modern64),
    )
    if np.any(nm_pre_1989 | az_pre_1989):
        batch4_allowance = np.where(nm_pre_1989 | az_pre_1989, 0.0, batch4_allowance)
    return batch4_allowance


class medicaid_ltss_csra(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    documentation = (
        "Modeled community spouse resource allowance before court or "
        "fair-hearing adjustments. Texas, Delaware, New Jersey, Ohio, "
        "Oregon, Alabama, Indiana, Idaho, Arizona, Tennessee, and New "
        "Mexico apply their floor, half of the first-period snapshot, and "
        "federal cap (42 USC 1396r-5(c)(1)(A) and (f)(2); N.J.A.C. "
        "10:71-4.8(a)1, modeling post-September 30, 1989 "
        "institutionalizations; N.J.A.C. 10:71-4.8(a) excludes stays begun "
        "before September 30, 1989, which return zero when flagged via "
        "nj_medicaid_ltss_pre_october_1989_institutionalization; Ohio Admin. "
        "Code 5160:1-6-04(E)(4)(a)(i)-(ii); OAR 461-160-0580(2); Ala. Admin. Code r. "
        "560-X-25-.16(2)(h) and (9); 405 IAC 2-3-14, 2-3-17, and 2-3-26; IDAPA "
        "16.03.05.736 and .742-.743, following the exact federal bounds in "
        "Idaho's approved State Plan SPAs ID-20-0001 and ID-21-0010; "
        "A.A.C. R9-28-410(B)(1); Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(n)1-2 (formerly (m)1-2); N.M. Admin. Code "
        "§§ 8.281.500.15(B) and 8.200.510.11(LL), following federal "
        "42 USC 1396r-5(f)(2)(A) and (g) service-year bounds rather than "
        "onset-year frozen caps, see us-nm:medicaid-ltss-onset-year-csra-cap). "
        "Under 42 USC 1396r-5(e)(2)(C) and "
        "(f)(2)(A) and Oregon's State Plan, upward annuity-based CSRA "
        "revisions for a community-spouse income shortfall remain post-"
        "initial fair-hearing or court adjustments and are unmodeled. "
        "Florida (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1) and Georgia (GA DHS Medicaid Policy Manual "
        "§ 2502 and Appendix A1) allocate the flat federal maximum "
        "regardless of snapshot. Colorado establishes the CSRA at initial "
        "eligibility from application-date countable resources up to the "
        "federal maximum (10 CCR 2505-10 § 8.100.7.L and M.1.a); continuing "
        "months return any explicit prior intake award "
        "(co_medicaid_ltss_prior_csra_award) without recalculating from "
        "later community-spouse balances or inflating a prior award with "
        "a later year's federal maximum (returning zero when unspecified). "
        "Washington selects its statutory branch from the "
        "actual year and month in which the most recent continuous "
        "institutionalization began: before October 1989 there is no CSRA "
        "allocation; October 1989 through July 2003 uses the federal "
        "maximum; August 2003 onward uses Washington's floor, half of the "
        "beginning-month snapshot, and federal cap. The historical pre-1989 "
        "resource counting rule is implemented separately in the resource "
        "eligibility screen. The allowance is informational during "
        "continuing eligibility, except where it bounds applicant-held "
        "resources awaiting transfer during an active state transfer window. "
        "For South Dakota, ARSD 67:46:07:02 (as amended by 43 SDR 31, eff. "
        "Sept. 12, 2016, which repealed the prior 30-day reassessment "
        "sentence) and the surviving general phrasing of SDCL § 28-6-17 "
        "('beginning of a continuous period of institutionalization') are "
        "reconciled under federal statute-first 42 USC 1396r-5(c)(1)(A) so "
        "the snapshot is fixed at the beginning of the first continuous "
        "period of institutionalization."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-01_Medicaid_Only_Income_and_Resources_Standards.pdf",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-26",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=54",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ID/ID-20-0001.pdf#page=4",
        "https://www.medicaid.gov/Medicaid/spa/downloads/ID-21-0010.pdf#page=4",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.srca.nm.gov/nmac-home/new-mexico-register/volume-xxxvii-issue-16/adopted-rules-issue-16/",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:02",
        "https://sdlegislature.gov/Rules/Administrative/67:46:07:06",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=24",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://www.law.cornell.edu/regulations/kentucky/907-KAR-20-035",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2231-CSRP-1.pdf",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-26-SS-003",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        washington = state == states.WA
        florida = state == states.FL
        colorado = state == states.CO
        oregon = state == states.OR
        ohio = state == states.OH
        alabama = state == states.AL
        georgia = state == states.GA
        indiana = state == states.IN
        idaho = state == states.ID
        arizona = state == states.AZ
        tennessee = state == states.TN
        new_mexico = state == states.NM
        south_dakota = state == states.SD
        alaska = state == states.AK
        mississippi = state == states.MS
        oklahoma = state == states.OK
        kentucky = state == states.KY
        arkansas = state == states.AR
        iowa = state == states.IA
        nevada = state == states.NV
        south_carolina = state == states.SC
        wyoming = state == states.WY
        virginia = state == states.VA
        pennsylvania = state == states.PA
        michigan = state == states.MI
        wisconsin = state == states.WI
        rhode_island = state == states.RI
        louisiana = state == states.LA
        west_virginia = state == states.WV
        maryland = state == states.MD
        north_carolina = state == states.NC
        kansas = state == states.KS
        nebraska = state == states.NE
        utah = state == states.UT
        montana = state == states.MT
        north_dakota = state == states.ND
        massachusetts = state == states.MA
        minnesota = state == states.MN
        missouri = state == states.MO
        connecticut = state == states.CT
        illinois = state == states.IL
        maine = state == states.ME
        new_hampshire = state == states.NH
        vermont = state == states.VT
        hawaii = state == states.HI
        california = state == states.CA
        new_york = state == states.NY
        district_of_columbia = state == states.DC
        floor = select(
            [
                (state == states.TX)
                | (state == states.NJ)
                | ohio
                | oregon
                | alabama
                | indiana
                | idaho
                | arizona
                | tennessee
                | new_mexico
                | south_dakota
                | oklahoma
                | kentucky
                | arkansas
                | iowa
                | virginia
                | pennsylvania
                | michigan
                | rhode_island
                | west_virginia
                | maryland
                | north_carolina
                | kansas
                | nebraska
                | utah
                | montana
                | north_dakota
                | missouri
                | new_hampshire
                | district_of_columbia,
                state == states.DE,
                washington,
                south_carolina,
                wisconsin,
                connecticut,
                new_york,
            ],
            [
                p.federal.csra.minimum,
                max_(p.de.csra.state_minimum, p.federal.csra.minimum),
                max_(p.wa.csra.state_minimum, p.federal.csra.minimum),
                max_(p.sc.csra.state_minimum, p.federal.csra.minimum),
                max_(p.wi.csra.minimum, p.federal.csra.minimum),
                max_(p.ct.csra.minimum, p.federal.csra.minimum),
                max_(p.ny.csra.state_minimum, p.federal.csra.minimum),
            ],
            default=0,
        )
        has_spouse = person("medicaid_ltss_has_community_spouse", period)
        batch4_preserve = arizona | tennessee | new_mexico
        nj_pre_1989 = (state == states.NJ) & person(
            "nj_medicaid_ltss_pre_october_1989_institutionalization", period
        )
        az_pre_1989 = arizona & _resolve_row_carried_pre_1989_flag(
            person, period, "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
        )
        nm_pre_1989 = (state == states.NM) & _resolve_row_carried_pre_1989_flag(
            person, period, "nm_medicaid_ltss_pre_sept_30_1989_institutionalization"
        )
        sd_pre_1989 = (state == states.SD) & person(
            "sd_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ok_pre_1989 = (state == states.OK) & person(
            "ok_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ky_pre_1989 = (state == states.KY) & person(
            "ky_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ar_pre_1989 = (state == states.AR) & person(
            "ar_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ia_pre_1989 = iowa & person(
            "ia_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nv_pre_1989 = nevada & person(
            "nv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        sc_pre_1989 = south_carolina & person(
            "sc_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wy_pre_1989 = wyoming & person(
            "wy_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        va_pre_1989 = virginia & person(
            "va_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        pa_pre_1989 = pennsylvania & person(
            "pa_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        mi_pre_1989 = michigan & person(
            "mi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wi_pre_1989 = wisconsin & person(
            "wi_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        ri_pre_1989 = rhode_island & person(
            "ri_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        la_pre_1989 = louisiana & person(
            "la_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        wv_pre_1989 = west_virginia & person(
            "wv_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        md_pre_1989 = maryland & person(
            "md_medicaid_ltss_first_institutionalized_before_oct_1989", period
        )
        nc_pre_1989 = north_carolina & person(
            "nc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ks_pre_1989 = kansas & person(
            "ks_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ne_pre_1989 = nebraska & person(
            "ne_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ut_pre_1989 = utah & person(
            "ut_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # Candidate: us-mt:medicaid-ltss-pre-mcca-cutoff
        # Candidate: us-mt:medicaid-ltss-csra-snapshot-date
        mt_pre_1989 = montana & person(
            "mt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nd_pre_1989 = north_dakota & person(
            "nd_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # Candidate: us-ma:medicaid-ltss-csra-most-recent-vs-first-snapshot
        ma_pre_1989 = massachusetts & person(
            "ma_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mn_pre_1989 = minnesota & person(
            "mn_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        mo_pre_1989 = missouri & person(
            "mo_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ct_pre_1989 = connecticut & person(
            "ct_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        il_pre_1989 = illinois & person(
            "il_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        me_pre_1989 = maine & person(
            "me_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        nh_pre_1989 = new_hampshire & person(
            "nh_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        vt_pre_1989 = vermont & person(
            "vt_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        hi_pre_1989 = hawaii & person(
            "hi_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ca_pre_1989 = california & person(
            "ca_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        ny_pre_1989 = new_york & person(
            "ny_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        dc_pre_1989 = district_of_columbia & person(
            "dc_medicaid_ltss_first_institutionalized_before_sept_30_1989", period
        )
        # 8.281.500.15(B)(1)(h) and (3)-(5) NMAC (NM), AHCCCS EPM MA0707 (AZ),
        # and TennCare Resource Assessment § 7.b (TN): an assessed CSRA
        # persists across calendar-year boundaries on continuing cases absent a
        # qualifying revision rather than jumping to the later year's federal
        # maximum. Honor an explicit nm_medicaid_ltss_prior_csra_award override
        # in New Mexico, or automatically preserve the CSRA computed at the
        # most recent prior initial-determination month recorded in the
        # simulation (including ancestor branches and timing axes). Evaluate
        # Batch 4 before other states' Core snapshot read so mixed AZ/TX batches
        # probe a reformed snapshot formula strictly once and share the cached
        # result.
        if np.any(batch4_preserve & has_spouse & (~nm_pre_1989) & (~az_pre_1989)):
            batch4_allowance = _compute_batch4_csra_exact64(person, period, parameters)
        else:
            batch4_allowance = np.zeros(person.count, dtype=np.float64)
        need_first_snapshot = has_spouse & ~(
            batch4_preserve
            | washington
            | florida
            | georgia
            | colorado
            | alaska
            | mississippi
            | nj_pre_1989
            | sd_pre_1989
            | ok_pre_1989
            | ky_pre_1989
            | ar_pre_1989
            | ia_pre_1989
            | nv_pre_1989
            | sc_pre_1989
            | wy_pre_1989
            | va_pre_1989
            | pa_pre_1989
            | mi_pre_1989
            | wi_pre_1989
            | ri_pre_1989
            | la_pre_1989
            | wv_pre_1989
            | md_pre_1989
            | nc_pre_1989
            | ks_pre_1989
            | ne_pre_1989
            | ut_pre_1989
            | mt_pre_1989
            | nd_pre_1989
            | ma_pre_1989
            | mn_pre_1989
            | mo_pre_1989
            | ct_pre_1989
            | il_pre_1989
            | me_pre_1989
            | nh_pre_1989
            | vt_pre_1989
            | hi_pre_1989
            | california
            | ca_pre_1989
            | ny_pre_1989
            | dc_pre_1989
        )
        if np.any(need_first_snapshot):
            _reused_uncached_snap = None
            _sim_fs = getattr(person, "simulation", None)
            if _sim_fs is not None:
                _sh_fs = person.get_holder(
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
                )
                _pc_fs = getattr(_sh_fs, "_ltss_probe_cache", None)
                if _sh_fs is not None and isinstance(_pc_fs, dict):
                    _bn_fs = getattr(_sim_fs, "branch_name", "default")
                    if period not in _sh_fs.get_known_periods(branch_name=_bn_fs):
                        _sv_fs = _sim_fs.tax_benefit_system.variables.get(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
                        )
                        _sf_fs = _sv_fs.get_formula(period) if _sv_fs else None
                        _ce_fs = _pc_fs.get(
                            (
                                id(_sim_fs),
                                _bn_fs,
                                period,
                                getattr(_sim_fs, "_inputs_set", 0),
                                getattr(_sim_fs, "_ltss_drop_gen", 0),
                                id(_sv_fs),
                                id(_sf_fs),
                            )
                        )
                        if _ce_fs is not None:
                            from policyengine_core.simulations.simulation import (
                                _untraced as _untraced_fs,
                            )

                            if _ce_fs[4] is _untraced_fs(
                                _sim_fs.tax_benefit_system.parameters
                            )(period):
                                if not _ce_fs[0]:
                                    if _ce_fs[3] is not None:
                                        _reused_uncached_snap = np.broadcast_to(
                                            np.asarray(_ce_fs[3], dtype=np.float32),
                                            (person.count,),
                                        ).copy()
                                    elif _ce_fs[1] is not None:
                                        _reused_uncached_snap = np.broadcast_to(
                                            np.asarray(_ce_fs[1], dtype=np.float32),
                                            (person.count,),
                                        ).copy()
                                elif _ce_fs[3] is not None:
                                    _reused_uncached_snap = _ce_fs[3]
                                else:
                                    _fs_in_ps = [
                                        sp
                                        for sp in _sh_fs.get_input_periods(
                                            branch_name=_bn_fs
                                        )
                                        if sp.start <= period.start
                                    ]
                                    _fs_def_p = getattr(
                                        _sv_fs, "definition_period", None
                                    )
                                    _fs_has_up = bool(getattr(_sv_fs, "uprating", None))
                                    _fs_can_carry = bool(
                                        getattr(
                                            _sim_fs.tax_benefit_system,
                                            "auto_carry_over_input_variables",
                                            True,
                                        )
                                        and getattr(_sv_fs, "calculate_output", None)
                                        is None
                                    )
                                    _fs_up_sps = (
                                        [
                                            sp
                                            for sp in _fs_in_ps
                                            if sp.unit == _fs_def_p
                                            and sp.start < period.start
                                        ]
                                        if _fs_has_up
                                        else []
                                    )
                                    if _fs_up_sps:
                                        _fs_sp = max(
                                            _fs_up_sps,
                                            key=lambda sp: _core_latest_input_key(
                                                sp, _fs_def_p
                                            ),
                                        )
                                        _fs_raw = _sh_fs.get_array(
                                            _fs_sp, branch_name=_bn_fs
                                        )
                                        if _fs_raw is not None:
                                            _fs_upf, _ = _core_uprating_factor(
                                                _sim_fs, _sv_fs, _fs_sp, period
                                            )
                                            _reused_uncached_snap = (
                                                np.broadcast_to(
                                                    np.asarray(
                                                        _fs_raw, dtype=np.float32
                                                    ),
                                                    (person.count,),
                                                )
                                                * _fs_upf
                                            ).astype(np.float32)
                                    elif _fs_in_ps and _fs_can_carry:
                                        _fs_sp = max(
                                            _fs_in_ps,
                                            key=lambda sp: _core_latest_input_key(
                                                sp, _fs_def_p
                                            ),
                                        )
                                        _fs_raw = _sh_fs.get_array(
                                            _fs_sp, branch_name=_bn_fs
                                        )
                                        if _fs_raw is not None:
                                            _reused_uncached_snap = np.broadcast_to(
                                                np.asarray(_fs_raw, dtype=np.float32),
                                                (person.count,),
                                            ).copy()
                                    if _reused_uncached_snap is None:
                                        _reused_uncached_snap = np.full(
                                            person.count,
                                            np.float32(_sv_fs.default_value),
                                            dtype=np.float32,
                                        )
                                if (
                                    _reused_uncached_snap is not None
                                    and getattr(_sv_fs, "defined_for", None) is not None
                                ):
                                    _df_fs = (
                                        np.asarray(
                                            _sim_fs.calculate(
                                                _sv_fs.defined_for,
                                                period,
                                                map_to=_sv_fs.entity.key,
                                            )
                                        )
                                        > 0
                                    )
                                    _reused_uncached_snap = np.where(
                                        _df_fs,
                                        _reused_uncached_snap,
                                        np.float32(_sv_fs.default_value),
                                    )
            if _reused_uncached_snap is not None:
                first_snapshot = _reused_uncached_snap
            else:
                first_snapshot = person(
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                    period,
                )
        else:
            first_snapshot = np.zeros(person.count, dtype=np.float32)
        if np.any(need_first_snapshot):
            first_snapshot_cents = _read_optional_snapshot_cents(person, period)
        else:
            first_snapshot_cents = np.full(person.count, -1, dtype=np.int64)
        first_snapshot_res = person(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual",
            period,
        )
        first_snapshot64 = where(
            first_snapshot_cents >= 0,
            first_snapshot_cents.astype(np.float64) / 100.0,
            np.asarray(first_snapshot, dtype=np.float64)
            + np.asarray(first_snapshot_res, dtype=np.float64),
        )
        # Cal. Welf. & Inst. Code § 14006.2 & ACWDL 90-01 § 50490.5 (p. 102):
        # California computes the CSRA strictly from combined countable
        # nonexempt property at Medi-Cal application when provided; when
        # omitted at initial eligibility, verified application-month combined
        # resources establish the snapshot. A first-institutionalization
        # snapshot never overrides California's application-date rule.
        ca_app_snap = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application", period
        )
        ca_app_snap_cents = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application_cents", period
        )
        ca_app_snap_res = person(
            "ca_medicaid_ltss_couple_countable_resources_at_application_precision_residual",
            period,
        )
        ca_has_app_snap = (ca_app_snap_cents >= 0) | (ca_app_snap >= 0)
        ca_app_snap64 = where(
            ca_app_snap_cents >= 0,
            ca_app_snap_cents.astype(np.float64) / 100.0,
            np.asarray(ca_app_snap, dtype=np.float64)
            + np.asarray(ca_app_snap_res, dtype=np.float64),
        )
        ca_snapshot64 = where(ca_has_app_snap, ca_app_snap64, 0.0)
        snapshot = where(
            washington,
            np.asarray(
                person(
                    "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization",
                    period,
                ),
                dtype=np.float64,
            ),
            where(california, ca_snapshot64, first_snapshot64),
        )
        modern = np.minimum(
            np.maximum(
                snapshot * float(p.federal.csra.snapshot_share),
                np.asarray(floor, dtype=np.float64),
            ),
            float(p.federal.csra.maximum),
        )
        is_initial = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
        )

        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        own_cents = person("medicaid_ltss_countable_resources_cents", period)
        spouse_cents = person(
            "medicaid_ltss_community_spouse_countable_resources_cents", period
        )
        own_raw = person("medicaid_ltss_countable_resources", period)
        spouse_raw = person(
            "medicaid_ltss_community_spouse_countable_resources", period
        )
        own_resources = where(
            own_cents >= 0,
            own_cents.astype(np.float64) / 100.0,
            _recover_cents(own_raw),
        )
        spouse_resources = where(
            spouse_cents >= 0,
            spouse_cents.astype(np.float64) / 100.0,
            _recover_cents(spouse_raw),
        )
        # Preserve exact float32 sum for Colorado when no integer cents override
        # is supplied (avoiding 1-cent upward drift at e.g. $132,000.01 + $10,000.18).
        any_co_cents = (own_cents >= 0) | (spouse_cents >= 0)
        legacy_couple_resources = np.maximum(
            np.asarray(own_raw, dtype=np.float32)
            + np.asarray(spouse_raw, dtype=np.float32),
            np.float32(0.0),
        ).astype(np.float64)
        current_couple_resources = where(
            any_co_cents,
            np.maximum(own_resources + spouse_resources, 0.0),
            legacy_couple_resources,
        )
        # 10 CCR 2505-10 § 8.100.7.L–M establishes Colorado's CSRA at initial
        # eligibility from application-date combined countable resources (capped
        # at the federal maximum), not from an earlier snapshot. Continuing
        # months preserve only an explicit prior intake award rather than
        # recalculating from later balances or a later year's higher maximum.
        co_prior_award = person("co_medicaid_ltss_prior_csra_award", period)
        colorado_allowance = where(
            is_initial,
            min_(current_couple_resources, p.federal.csra.maximum),
            where(co_prior_award >= 0, co_prior_award, 0),
        )
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        # WAC 182-513-1355(2)(a), (3)(a), and (3)(b). Both statutory
        # boundaries are the first day of the month, so year/month suffices.
        nv_prior_award = person("nv_medicaid_ltss_prior_csra_award", period)
        la_prior_award = person("la_medicaid_ltss_prior_csra_award", period)
        il_prior_award = person("il_medicaid_ltss_prior_csra_award", period)
        # Illinois HFS PRN260122A / 89 Ill. Adm. Code § 120.379: continuing
        # cases retain the established intake-year CSRA award (e.g., $135,648
        # established in Dec. 2025) rather than re-indexing to the current
        # year's amount ($143,172 in 2026). Check explicit prior award (raw
        # input without cross-year uprating) first, then any earlier explicitly
        # True initial-determination month (explicit marker == 1) in the sim.
        il_prior_award_exact = np.asarray(il_prior_award, dtype=np.float64)
        il_established_award = np.full(
            person.count, float(p.il.csra.maximum), dtype=np.float64
        )
        if np.any(illinois & ~is_initial):
            sim_il = getattr(person, "simulation", None)
            if sim_il is not None:
                bn_il = getattr(sim_il, "branch_name", "default")
                il_pa_h = person.get_holder("il_medicaid_ltss_prior_csra_award")
                if il_pa_h is not None:
                    pa_ps = sorted(
                        (
                            ip
                            for ip in il_pa_h.get_input_periods(branch_name=bn_il)
                            if ip.start <= period.start
                        ),
                        key=lambda ip: ip.start,
                        reverse=True,
                    )
                    resolved_pa = np.zeros(person.count, dtype=bool)
                    il_pa_raw = np.full(person.count, -1.0, dtype=np.float64)
                    for ip in pa_ps:
                        if np.all(resolved_pa):
                            break
                        arr_pa = il_pa_h.get_array(ip, branch_name=bn_il)
                        if arr_pa is None:
                            continue
                        vals_pa = np.asarray(arr_pa, dtype=np.float64)
                        has_pa = (vals_pa >= 0.0) & ~resolved_pa
                        il_pa_raw = np.where(has_pa, vals_pa, il_pa_raw)
                        resolved_pa = resolved_pa | has_pa
                    il_prior_award_exact = np.where(
                        resolved_pa, il_pa_raw, il_prior_award_exact
                    )
                init_mk_h = person.get_holder(
                    "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
                )
                init_h = person.get_holder(
                    "medicaid_ltss_is_initial_eligibility_determination"
                )
                if init_h is not None:
                    earlier_init_ps = sorted(
                        (
                            ip
                            for ip in init_h.get_input_periods(branch_name=bn_il)
                            if ip.start < period.start
                        ),
                        key=lambda ip: ip.start,
                        reverse=True,
                    )
                    resolved_il = np.zeros(person.count, dtype=bool)
                    for ip in earlier_init_ps:
                        if np.all(resolved_il):
                            break
                        ip_arr = init_h.get_array(ip, branch_name=bn_il)
                        if ip_arr is None:
                            continue
                        ip_bool = np.asarray(ip_arr, dtype=bool)
                        mk_arr = (
                            init_mk_h.get_array(ip, branch_name=bn_il)
                            if init_mk_h is not None
                            else None
                        )
                        if mk_arr is not None:
                            # Marker == 1 means explicitly supplied in ip; check
                            # ip_bool too so explicit False in June/July never
                            # overwrites an earlier intake-year CSRA.
                            ip_true = (
                                (np.asarray(mk_arr, dtype=np.int32) == 1)
                                & ip_bool
                                & ~resolved_il
                            )
                        else:
                            ip_true = ip_bool & ~resolved_il
                        if np.any(ip_true):
                            try:
                                p_ip = parameters(
                                    ip
                                ).gov.hhs.medicaid.eligibility.long_term_care.financial
                                ip_std = float(p_ip.il.csra.maximum)
                                ip_fed_max = float(p_ip.federal.csra.maximum)
                            except Exception:
                                ip_std = float(p.il.csra.maximum)
                                ip_fed_max = float(p.federal.csra.maximum)
                            ip_val = np.minimum(
                                np.maximum(
                                    snapshot * float(p.federal.csra.snapshot_share),
                                    ip_std,
                                ),
                                ip_fed_max,
                            )
                            il_established_award = np.where(
                                ip_true, ip_val, il_established_award
                            )
                            resolved_il = resolved_il | ip_true
        # 42 U.S.C. § 1396r-5(c), (f) & Approved SPA IL-23-0009 p. 6: Illinois's
        # statutory CSRA standard ($143,172 in 2026) is the state floor; initial
        # CSRA is max(state standard, min(50% onset snapshot, federal maximum)).
        il_initial_csra = np.minimum(
            np.maximum(
                snapshot * float(p.federal.csra.snapshot_share),
                float(p.il.csra.maximum),
            ),
            float(p.federal.csra.maximum),
        )
        il_allowance = where(
            ~is_initial & (il_prior_award_exact >= 0),
            il_prior_award_exact,
            where(~is_initial, il_established_award, il_initial_csra),
        )
        nv_allowance = where(
            ~is_initial & (nv_prior_award >= 0),
            nv_prior_award,
            p.federal.csra.maximum,
        )
        # California (W&I Code § 14006.2; ACWDL 90-01 § 50490.5 p. 102; ACWDL 26-02):
        # 100% of combined countable assets at Medi-Cal application up to the
        # federal maximum. When application-date snapshot is omitted at initial
        # eligibility, verified application-month combined resources establish
        # the snapshot; on continuing determinations without an explicit
        # application snapshot, return 0 rather than falling back to a
        # first-institutionalization snapshot.
        ca_eff_snapshot64 = where(
            ca_has_app_snap,
            ca_app_snap64,
            where(
                is_initial,
                np.maximum(own_resources + spouse_resources, 0.0),
                0.0,
            ),
        )
        ca_allowance = np.minimum(
            np.maximum(ca_eff_snapshot64, 0.0), float(p.federal.csra.maximum)
        )
        allowance = select(
            [
                washington & (onset < p.wa.csra.maximum_regime_start),
                washington & (onset < p.wa.csra.snapshot_regime_start),
                nj_pre_1989
                | nm_pre_1989
                | az_pre_1989
                | sd_pre_1989
                | ok_pre_1989
                | ky_pre_1989
                | ar_pre_1989
                | ia_pre_1989
                | nv_pre_1989
                | sc_pre_1989
                | wy_pre_1989
                | va_pre_1989
                | pa_pre_1989
                | mi_pre_1989
                | wi_pre_1989
                | ri_pre_1989
                | la_pre_1989
                | wv_pre_1989
                | md_pre_1989
                | nc_pre_1989
                | ks_pre_1989
                | ne_pre_1989
                | ut_pre_1989
                | mt_pre_1989
                | nd_pre_1989
                | ma_pre_1989
                | mn_pre_1989
                | mo_pre_1989
                | ct_pre_1989
                | il_pre_1989
                | me_pre_1989
                | nh_pre_1989
                | vt_pre_1989
                | hi_pre_1989
                | ca_pre_1989
                | ny_pre_1989
                | dc_pre_1989,
                # Minn. Stat. § 256B.059 subd. 3; 10-144 C.M.R. ch. 332 § 14-4.3; VT HBEE § 29.04; HAR § 17-1725.1-31: flat federal maximum CSRA
                florida
                | georgia
                | alaska
                | mississippi
                | wyoming
                | minnesota
                | maine
                | vermont
                | hawaii,
                # Candidate: us-ma:medicaid-ltss-csra-unindexed-regulation
                # Massachusetts (130 CMR 520.016(B)(2)(a) & 42 U.S.C.
                # § 1396r-5(f)(2)(A)(i)): 100% of combined snapshot assets
                # clamped between federal statutory minimum and maximum.
                massachusetts,
                california,
                illinois,
                louisiana,
                nevada,
                colorado,
                batch4_preserve,
            ],
            [
                0,
                p.federal.csra.maximum,
                0,
                p.federal.csra.maximum,
                np.clip(
                    np.maximum(snapshot, 0.0),
                    float(p.federal.csra.minimum),
                    float(p.federal.csra.maximum),
                ),
                ca_allowance,
                il_allowance,
                where(
                    ~is_initial & (la_prior_award >= 0),
                    la_prior_award,
                    p.federal.csra.maximum,
                ),
                nv_allowance,
                colorado_allowance,
                batch4_allowance,
            ],
            default=modern,
        )
        supported = (
            (state == states.TX)
            | (state == states.DE)
            | washington
            | (state == states.NJ)
            | florida
            | colorado
            | ohio
            | oregon
            | alabama
            | georgia
            | indiana
            | idaho
            | arizona
            | tennessee
            | new_mexico
            | south_dakota
            | alaska
            | mississippi
            | oklahoma
            | kentucky
            | arkansas
            | iowa
            | nevada
            | south_carolina
            | wyoming
            | virginia
            | pennsylvania
            | michigan
            | wisconsin
            | rhode_island
            | louisiana
            | west_virginia
            | maryland
            | north_carolina
            | kansas
            | nebraska
            | utah
            | montana
            | north_dakota
            | massachusetts
            | minnesota
            | missouri
            | connecticut
            | illinois
            | maine
            | new_hampshire
            | vermont
            | hawaii
            | california
            | new_york
            | district_of_columbia
        )
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        csra_cents = person("medicaid_ltss_csra_cents", period)
        mi_existing_ssi_exc = michigan & person(
            "mi_medicaid_ltss_existing_ssi_related_recipient_exception", period
        )
        computed = where(
            has_spouse & supported & (~washington | valid_onset) & ~mi_existing_ssi_exc,
            allowance,
            0,
        )
        computed = where(
            csra_cents >= 0, csra_cents.astype(np.float64) / 100.0, computed
        )
        csra_ov = person("medicaid_ltss_csra_override", period)
        return where(csra_ov >= 0, csra_ov, computed)
