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

COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
COST_OF_CARE_VAR = "medicaid_ltss_cost_of_care"
COST_OF_CARE_MARKER_VAR = "medicaid_ltss_cost_of_care_explicit_marker"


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


def preprocess_ltss_mn_situation(situation, default_period=None):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit per-person medicaid_ltss_countable_income inputs into
       medicaid_ltss_countable_income_override so Core does not skip the
       derived formula for non-overridden rows in mixed-person simulations.
    2. Compute float64-minus-float32 precision residuals for currency inputs so
       cent-exact thresholds above $131,072 are preserved automatically.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    axes = situation.get("axes")
    ci_in_axes = False
    coc_axis_periods = set()
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if isinstance(ax, dict):
                    if ax.get("name") == COUNTABLE_INCOME_VAR:
                        ci_in_axes = True
                    if ax.get("name") == COST_OF_CARE_VAR:
                        ax_p = ax.get("period", default_period)
                        if ax_p is not None:
                            coc_axis_periods.add(str(ax_p))
    needs_copy = bool(coc_axis_periods)
    for p_data in people.values():
        if not isinstance(p_data, dict):
            continue
        if (
            (not ci_in_axes and COUNTABLE_INCOME_VAR in p_data)
            or COST_OF_CARE_VAR in p_data
            or any(k in p_data for k in PRECISION_RESIDUAL_MAP)
        ):
            needs_copy = True
            break
    if not needs_copy:
        return situation
    out = deepcopy(situation)
    for p_data in out["people"].values():
        if not isinstance(p_data, dict):
            continue
        if coc_axis_periods:
            m_dict = (
                dict(p_data.get(COST_OF_CARE_MARKER_VAR, {}))
                if isinstance(p_data.get(COST_OF_CARE_MARKER_VAR), dict)
                else {}
            )
            for ax_p in coc_axis_periods:
                m_dict[ax_p] = True
            p_data[COST_OF_CARE_MARKER_VAR] = m_dict
        if COST_OF_CARE_VAR in p_data:
            raw_coc = p_data[COST_OF_CARE_VAR]
            if raw_coc is None:
                pass
            elif isinstance(raw_coc, dict):
                non_null_keys = [k for k, v in raw_coc.items() if v is not None]
                if non_null_keys:
                    m_dict = (
                        dict(p_data.get(COST_OF_CARE_MARKER_VAR, {}))
                        if isinstance(p_data.get(COST_OF_CARE_MARKER_VAR), dict)
                        else {}
                    )
                    for k in non_null_keys:
                        m_dict[k] = True
                    p_data[COST_OF_CARE_MARKER_VAR] = m_dict
            elif default_period is not None:
                m_dict = (
                    dict(p_data.get(COST_OF_CARE_MARKER_VAR, {}))
                    if isinstance(p_data.get(COST_OF_CARE_MARKER_VAR), dict)
                    else {}
                )
                m_dict[str(default_period)] = True
                p_data[COST_OF_CARE_MARKER_VAR] = m_dict
            else:
                p_data[COST_OF_CARE_MARKER_VAR] = True
        if not ci_in_axes and COUNTABLE_INCOME_VAR in p_data:
            raw_val = p_data.pop(COUNTABLE_INCOME_VAR)
            if COUNTABLE_INCOME_OVERRIDE_VAR not in p_data:
                p_data[COUNTABLE_INCOME_OVERRIDE_VAR] = raw_val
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
                    r = _scalar_residual(v)
                    if r != 0.0 or k not in res_dict:
                        res_dict[k] = r
                if res_dict:
                    p_data[res_name] = res_dict
            else:
                r = _scalar_residual(raw_val)
                if r != 0.0:
                    p_data[res_name] = r
    return out


def install_ltss_mn_input_hooks():
    """Capture float64-minus-float32 precision residuals on post-build set_input calls."""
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
        if (
            res_name is not None
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
        ):
            try:
                arr64 = _to_float64_array(array)
                arr32_64 = arr64.astype(np.float32).astype(np.float64)
                diff = arr64 - arr32_64
                diff = np.where(np.isfinite(diff), diff, 0.0)
                residual = diff.astype(np.float32)
            except (TypeError, ValueError, OverflowError, SyntaxError):
                residual = None
        result = set_input(holder, period, array, branch_name)
        if residual is not None:
            sim = getattr(holder, "simulation", None)
            if sim is not None and res_name in sim.tax_benefit_system.variables:
                res_holder = sim.get_holder(res_name)
                if not res_holder.variable.is_neutralized:
                    set_input(res_holder, period, residual, branch_name)
        if (
            var_name == COST_OF_CARE_VAR
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
        ):
            sim = getattr(holder, "simulation", None)
            if (
                sim is not None
                and COST_OF_CARE_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                m_holder = sim.get_holder(COST_OF_CARE_MARKER_VAR)
                if not m_holder.variable.is_neutralized:
                    arr_in = np.asarray(array)
                    m_val = (
                        np.ones(arr_in.shape, dtype=bool) if arr_in.ndim > 0 else True
                    )
                    set_input(m_holder, period, m_val, branch_name)
        if (
            var_name == COUNTABLE_INCOME_VAR
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
        ):
            sim = getattr(holder, "simulation", None)
            if (
                sim is not None
                and COUNTABLE_INCOME_OVERRIDE_VAR in sim.tax_benefit_system.variables
            ):
                try:
                    arr64 = _to_float64_array(array)
                except (TypeError, ValueError, OverflowError, SyntaxError):
                    arr64 = None
                if arr64 is not None:
                    ov_holder = sim.get_holder(COUNTABLE_INCOME_OVERRIDE_VAR)
                    if not ov_holder.variable.is_neutralized:
                        set_input(
                            ov_holder, period, arr64.astype(np.float32), branch_name
                        )
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                    for dep in (
                        "medicaid_ltss_financial_pathway",
                        "is_medicaid_ltss_income_eligible",
                        "medicaid_ltss_csra_resource_eligible",
                        "is_medicaid_ltss_financial_threshold_eligible",
                    ):
                        if dep in sim.tax_benefit_system.variables:
                            dep_h = sim.get_holder(dep)
                            if dep_h is not None and p_obj not in set(
                                dep_h.get_input_periods(branch_name=branch_name)
                            ):
                                dep_h.delete_arrays(p_obj)
                    fc = getattr(sim, "_fast_cache", None)
                    if isinstance(fc, dict):
                        fc.clear()
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision

    delete_arrays = Holder.delete_arrays
    if not getattr(delete_arrays, "_clears_ltss_mn_overrides", False):

        @wraps(delete_arrays)
        def delete_arrays_with_ltss_cleanup(holder, period=None, *args, **kwargs):
            result = delete_arrays(holder, period, *args, **kwargs)
            var_name = holder.variable.name
            sim = getattr(holder, "simulation", None)
            if sim is None:
                return result
            cleanup_vars = []
            if var_name == COUNTABLE_INCOME_VAR:
                cleanup_vars.extend(
                    [
                        COUNTABLE_INCOME_OVERRIDE_VAR,
                        "medicaid_ltss_countable_income_precision_residual",
                    ]
                )
            elif var_name == COST_OF_CARE_VAR:
                cleanup_vars.extend(
                    [
                        COST_OF_CARE_MARKER_VAR,
                        "medicaid_ltss_cost_of_care_precision_residual",
                    ]
                )
            elif var_name in PRECISION_RESIDUAL_MAP:
                cleanup_vars.append(PRECISION_RESIDUAL_MAP[var_name])
            for cv in cleanup_vars:
                if cv in sim.tax_benefit_system.variables:
                    ch = sim.get_holder(cv)
                    if ch is not None:
                        delete_arrays(ch, period, *args, **kwargs)
            if cleanup_vars:
                for dep in (
                    "medicaid_ltss_countable_income",
                    "medicaid_ltss_financial_pathway",
                    "is_medicaid_ltss_income_eligible",
                    "medicaid_ltss_csra_resource_eligible",
                    "is_medicaid_ltss_financial_threshold_eligible",
                ):
                    if dep != var_name and dep in sim.tax_benefit_system.variables:
                        dep_h = sim.get_holder(dep)
                        if dep_h is not None:
                            delete_arrays(dep_h, period, *args, **kwargs)
                fc = getattr(sim, "_fast_cache", None)
                if isinstance(fc, dict):
                    fc.clear()
            return result

        delete_arrays_with_ltss_cleanup._clears_ltss_mn_overrides = True
        Holder.delete_arrays = delete_arrays_with_ltss_cleanup
