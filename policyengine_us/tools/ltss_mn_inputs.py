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
    "wi_medicaid_ltss_private_pay_cost_of_care": (
        "wi_medicaid_ltss_private_pay_cost_of_care_precision_residual"
    ),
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
STUDENT_REG_VAR = "medicaid_ltss_is_ssi_regularly_attending_student"
STUDENT_REG_MARKER_VAR = (
    "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker"
)
MONTHLY_AGE_VAR = "monthly_age"
MONTHLY_AGE_MARKER_VAR = "medicaid_ltss_monthly_age_explicit_marker"
AGE_VAR = "age"
AGE_MARKER_VAR = "medicaid_ltss_age_explicit_marker"

_LTSS_UPSTREAM_TRIGGERS = frozenset(
    (
        "ssi",
        "interest_income",
        "taxable_interest_income",
        "tax_exempt_interest_income",
        "dividend_income",
        "ordinary_dividend_income",
        "qualified_dividend_income",
        "non_qualified_dividend_income",
        "pension_income",
        "social_security",
        "employment_income",
        "self_employment_income",
        "age",
        "monthly_age",
        "birth_year",
        "social_security_birth_month",
        "social_security_birth_day",
        "is_full_time_student",
        "is_blind",
        "meets_ssi_disability_criteria",
        "is_ssi_aged_blind_disabled",
        "is_medicare_eligible",
        "medicare_enrolled",
    )
)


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


def compute_ltss_month_age(person, p_target, branch_name="default"):
    """Compute per-person SSA month-aware age and explicit-age presence mask."""
    yr_t = p_target.this_year
    sim_a = getattr(person, "simulation", None)
    sim_vars = sim_a.tax_benefit_system.variables if sim_a is not None else {}
    age_h = person.get_holder("age") if "age" in sim_vars else None
    age_m_h = person.get_holder(AGE_MARKER_VAR) if AGE_MARKER_VAR in sim_vars else None
    by_h = person.get_holder("birth_year") if "birth_year" in sim_vars else None
    bm_h = (
        person.get_holder("social_security_birth_month")
        if "social_security_birth_month" in sim_vars
        else None
    )
    bd_h = (
        person.get_holder("social_security_birth_day")
        if "social_security_birth_day" in sim_vars
        else None
    )
    ma_h = person.get_holder("monthly_age") if "monthly_age" in sim_vars else None
    ma_m_h = (
        person.get_holder(MONTHLY_AGE_MARKER_VAR)
        if MONTHLY_AGE_MARKER_VAR in sim_vars
        else None
    )

    def _latest_prior_input(holder_obj, target_yr):
        if holder_obj is None:
            return None
        in_ps = [
            ip
            for ip in holder_obj.get_input_periods(branch_name=branch_name)
            if ip.start <= target_yr.start
        ]
        if not in_ps:
            return None
        if target_yr in in_ps:
            return target_yr
        return max(in_ps, key=lambda ip: (ip.start, ip.stop))

    age_src_p = _latest_prior_input(age_h, yr_t)
    by_src_p = _latest_prior_input(by_h, yr_t)
    bm_src_p = _latest_prior_input(bm_h, yr_t)
    bd_src_p = _latest_prior_input(bd_h, yr_t)
    ma_in = ma_h is not None and (
        p_target in set(ma_h.get_input_periods(branch_name=branch_name))
    )

    if age_src_p is not None and age_src_p != yr_t:
        raw_age = age_h.get_array(age_src_p, branch_name=branch_name)
        if raw_age is not None:
            age_arr = np.asarray(raw_age, dtype=np.float64) + float(
                yr_t.start.year - age_src_p.start.year
            )
        else:
            age_arr = np.asarray(person("age", yr_t), dtype=np.float64)
    else:
        age_arr = np.asarray(person("age", yr_t), dtype=np.float64)

    age_in = age_src_p is not None
    if age_in:
        if age_m_h is not None and age_src_p in set(
            age_m_h.get_input_periods(branch_name=branch_name)
        ):
            m_arr = age_m_h.get_array(age_src_p, branch_name=branch_name)
            row_has_age = (
                np.asarray(m_arr, dtype=bool)
                if m_arr is not None
                else np.ones(person.count, dtype=bool)
            )
        else:
            row_has_age = np.ones(person.count, dtype=bool)
    else:
        row_has_age = np.zeros(person.count, dtype=bool)

    if by_src_p is not None:
        raw_by = (
            person("birth_year", yr_t)
            if by_src_p == yr_t
            else by_h.get_array(by_src_p, branch_name=branch_name)
        )
        by_arr = (
            np.asarray(raw_by, dtype=np.float64)
            if raw_by is not None
            else np.zeros_like(age_arr)
        )
        row_has_by = by_arr > 0
    else:
        by_arr = np.zeros_like(age_arr)
        row_has_by = np.zeros(person.count, dtype=bool)

    if bm_src_p is not None and bm_src_p != yr_t:
        raw_bm = bm_h.get_array(bm_src_p, branch_name=branch_name)
        bm_arr = (
            np.asarray(raw_bm, dtype=np.int64)
            if raw_bm is not None
            else np.asarray(person("social_security_birth_month", yr_t), dtype=np.int64)
        )
    else:
        bm_arr = np.asarray(person("social_security_birth_month", yr_t), dtype=np.int64)

    if bd_src_p is not None and bd_src_p != yr_t:
        raw_bd = bd_h.get_array(bd_src_p, branch_name=branch_name)
        bd_arr = (
            np.asarray(raw_bd, dtype=np.int64)
            if raw_bd is not None
            else np.asarray(person("social_security_birth_day", yr_t), dtype=np.int64)
        )
    else:
        bd_arr = np.asarray(person("social_security_birth_day", yr_t), dtype=np.int64)

    has_bm = bm_arr > 0
    eff_bd = np.where(bd_arr > 0, bd_arr, 2)
    cm = p_target.start.month
    before_bday = (cm < bm_arr) | ((cm == bm_arr) & (eff_bd > 1))

    by_age = p_target.start.year - by_arr
    age_consistent_with_by = row_has_age & (
        (age_arr == by_age) | (age_arr == by_age - 1)
    )
    ann_age = np.where(
        has_bm & row_has_by,
        by_age - before_bday.astype(np.float64),
        np.where(
            has_bm & ~row_has_by,
            age_arr - before_bday.astype(np.float64),
            np.where(
                row_has_by & ~age_consistent_with_by,
                by_age,
                age_arr,
            ),
        ),
    )

    if ma_in:
        ma_arr = np.asarray(person("monthly_age", p_target), dtype=np.float64)
        if ma_m_h is not None and p_target in set(
            ma_m_h.get_input_periods(branch_name=branch_name)
        ):
            ma_m_arr = ma_m_h.get_array(p_target, branch_name=branch_name)
            row_has_ma = (
                (ma_arr > 0) | np.asarray(ma_m_arr, dtype=bool)
                if ma_m_arr is not None
                else (ma_arr > 0)
            )
        else:
            row_has_ma = ma_arr > 0
        eff_age = np.where(row_has_ma, ma_arr, ann_age)
    else:
        row_has_ma = np.zeros(person.count, dtype=bool)
        eff_age = ann_age

    age_supplied = np.asarray(row_has_ma | row_has_age | row_has_by, dtype=bool)
    return eff_age, age_supplied


def preprocess_ltss_mn_situation(situation, default_period=None):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit per-person medicaid_ltss_countable_income inputs into
       medicaid_ltss_countable_income_override so Core does not skip the
       derived formula for non-overridden rows in mixed-person simulations.
    2. Compute float64-minus-float32 precision residuals for currency inputs so
       cent-exact thresholds above $131,072 are preserved automatically.
    3. Record per-person explicit markers for cost_of_care, student attendance,
       monthly_age, and age (including axis sweeps) to guarantee row isolation.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    axes = situation.get("axes")
    ci_in_axes = False
    coc_axis_periods = set()
    student_axis_periods = set()
    ma_axis_periods = set()
    age_axis_periods = set()
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if isinstance(ax, dict):
                    ax_name = ax.get("name")
                    ax_p = ax.get("period", default_period)
                    if ax_name == COUNTABLE_INCOME_VAR:
                        ci_in_axes = True
                    elif ax_name == COST_OF_CARE_VAR and ax_p is not None:
                        coc_axis_periods.add(str(ax_p))
                    elif ax_name == STUDENT_REG_VAR and ax_p is not None:
                        student_axis_periods.add(str(ax_p))
                    elif ax_name == MONTHLY_AGE_VAR and ax_p is not None:
                        ma_axis_periods.add(str(ax_p))
                    elif ax_name == AGE_VAR and ax_p is not None:
                        age_axis_periods.add(str(ax_p))
    needs_copy = bool(
        coc_axis_periods or student_axis_periods or ma_axis_periods or age_axis_periods
    )
    for p_data in people.values():
        if not isinstance(p_data, dict):
            continue
        if (
            (not ci_in_axes and COUNTABLE_INCOME_VAR in p_data)
            or COST_OF_CARE_VAR in p_data
            or STUDENT_REG_VAR in p_data
            or MONTHLY_AGE_VAR in p_data
            or AGE_VAR in p_data
            or any(k in p_data for k in PRECISION_RESIDUAL_MAP)
        ):
            needs_copy = True
            break
    if not needs_copy:
        return situation
    out = deepcopy(situation)

    def _mark_periods(p_data, var_key, marker_key, axis_periods):
        if axis_periods:
            m_dict = (
                dict(p_data.get(marker_key, {}))
                if isinstance(p_data.get(marker_key), dict)
                else {}
            )
            for ax_p in axis_periods:
                m_dict[ax_p] = True
            p_data[marker_key] = m_dict
        if var_key in p_data:
            raw_v = p_data[var_key]
            if raw_v is None:
                pass
            elif isinstance(raw_v, dict):
                non_null = [k for k, v in raw_v.items() if v is not None]
                if non_null:
                    m_dict = (
                        dict(p_data.get(marker_key, {}))
                        if isinstance(p_data.get(marker_key), dict)
                        else {}
                    )
                    for k in non_null:
                        m_dict[k] = True
                    p_data[marker_key] = m_dict
            elif default_period is not None:
                m_dict = (
                    dict(p_data.get(marker_key, {}))
                    if isinstance(p_data.get(marker_key), dict)
                    else {}
                )
                dp_key = (
                    str(pe_periods.period(default_period).this_year)
                    if var_key == AGE_VAR
                    else str(default_period)
                )
                m_dict[dp_key] = True
                p_data[marker_key] = m_dict
            else:
                p_data[marker_key] = True

    for p_data in out["people"].values():
        if not isinstance(p_data, dict):
            continue
        _mark_periods(
            p_data, COST_OF_CARE_VAR, COST_OF_CARE_MARKER_VAR, coc_axis_periods
        )
        _mark_periods(
            p_data, STUDENT_REG_VAR, STUDENT_REG_MARKER_VAR, student_axis_periods
        )
        _mark_periods(p_data, MONTHLY_AGE_VAR, MONTHLY_AGE_MARKER_VAR, ma_axis_periods)
        _mark_periods(p_data, AGE_VAR, AGE_MARKER_VAR, age_axis_periods)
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

    def _invalidate_ltss_downstream(
        sim,
        raw_delete_arrays,
        raw_set_input,
        exclude_var,
        period=None,
        branch_name="default",
    ):
        p_obj = None
        if period is not None:
            try:
                p_obj = pe_periods.period(period)
            except Exception:
                p_obj = period
        get_vis = getattr(sim, "_get_visible_branch_names", None)
        vis_branches = list(get_vis()) if callable(get_vis) else [branch_name]
        tbs_vars = sim.tax_benefit_system.variables
        dep_vars = [
            v_name
            for v_name in tbs_vars
            if "medicaid_ltss" in v_name
            and v_name != exclude_var
            and not v_name.endswith("_explicit_marker")
            and not v_name.endswith("_explicit_input_marker")
        ]
        for extra_v in (
            "ssi_earned_income",
            "ssi_unearned_income",
            "interest_income",
            "dividend_income",
            "ordinary_dividend_income",
            "monthly_age",
            "is_ssi_aged_blind_disabled",
        ):
            if extra_v in tbs_vars and extra_v != exclude_var:
                dep_vars.append(extra_v)
        for dep in dep_vars:
            dep_h = sim.get_holder(dep)
            if dep_h is None:
                continue
            for vb in vis_branches:
                vis_inputs = set(dep_h.get_input_periods(branch_name=vb))
                to_delete = [
                    kp
                    for kp in list(dep_h.get_known_periods(branch_name=vb))
                    if kp not in vis_inputs
                    and (p_obj is None or kp.stop >= p_obj.start)
                ]
                if not to_delete:
                    continue
                saved_inputs = {}
                for inp_p in vis_inputs:
                    if any(
                        inp_p.start <= td.stop and td.start <= inp_p.stop
                        for td in to_delete
                    ):
                        arr = dep_h.get_array(inp_p, branch_name=vb)
                        if arr is not None:
                            saved_inputs[inp_p] = arr.copy()
                for td in to_delete:
                    raw_delete_arrays(dep_h, td, branch_name=vb)
                for inp_p, arr_copy in saved_inputs.items():
                    raw_set_input(dep_h, inp_p, arr_copy, branch_name=vb)
        fc = getattr(sim, "_fast_cache", None)
        if isinstance(fc, dict):
            fc.clear()

    raw_delete_arrays_orig = Holder.delete_arrays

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
        sim = getattr(holder, "simulation", None)
        if residual is not None:
            if sim is not None and res_name in sim.tax_benefit_system.variables:
                res_holder = sim.get_holder(res_name)
                if not res_holder.variable.is_neutralized:
                    set_input(res_holder, period, residual, branch_name)
        if (
            var_name == COST_OF_CARE_VAR
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
        ):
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
        if (
            var_name in (STUDENT_REG_VAR, MONTHLY_AGE_VAR, AGE_VAR)
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
        ):
            m_var = (
                STUDENT_REG_MARKER_VAR
                if var_name == STUDENT_REG_VAR
                else (
                    MONTHLY_AGE_MARKER_VAR
                    if var_name == MONTHLY_AGE_VAR
                    else AGE_MARKER_VAR
                )
            )
            if sim is not None and m_var in sim.tax_benefit_system.variables:
                sm_holder = sim.get_holder(m_var)
                if not sm_holder.variable.is_neutralized:
                    arr_in = np.asarray(array)
                    m_val = (
                        np.ones(arr_in.shape, dtype=bool) if arr_in.ndim > 0 else True
                    )
                    set_input(sm_holder, period, m_val, branch_name)
        if (
            sim is not None
            and not _IN_BUILDER_LOAD.get()
            and not holder.variable.is_neutralized
            and (
                "medicaid_ltss" in var_name
                or res_name is not None
                or var_name in _LTSS_UPSTREAM_TRIGGERS
            )
            and not var_name.endswith("_precision_residual")
            and not var_name.endswith("_explicit_marker")
            and not var_name.endswith("_explicit_input_marker")
        ):
            _invalidate_ltss_downstream(
                sim,
                raw_delete_arrays_orig,
                set_input,
                exclude_var=var_name,
                period=None,
                branch_name=branch_name,
            )
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision

    delete_arrays = raw_delete_arrays_orig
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
            elif var_name == STUDENT_REG_VAR:
                cleanup_vars.append(STUDENT_REG_MARKER_VAR)
            elif var_name == MONTHLY_AGE_VAR:
                cleanup_vars.append(MONTHLY_AGE_MARKER_VAR)
            elif var_name == AGE_VAR:
                cleanup_vars.append(AGE_MARKER_VAR)
            elif var_name in PRECISION_RESIDUAL_MAP:
                cleanup_vars.append(PRECISION_RESIDUAL_MAP[var_name])
            for cv in cleanup_vars:
                if cv in sim.tax_benefit_system.variables:
                    ch = sim.get_holder(cv)
                    if ch is not None:
                        delete_arrays(ch, period, *args, **kwargs)
            should_inv = bool(cleanup_vars) or (
                ("medicaid_ltss" in var_name or var_name in _LTSS_UPSTREAM_TRIGGERS)
                and not var_name.endswith("_precision_residual")
                and not var_name.endswith("_explicit_marker")
                and not var_name.endswith("_explicit_input_marker")
            )
            if should_inv:
                bn = kwargs.get(
                    "branch_name",
                    args[0] if args else getattr(sim, "branch_name", "default"),
                )
                _invalidate_ltss_downstream(
                    sim,
                    delete_arrays,
                    set_input,
                    exclude_var=var_name,
                    period=None,
                    branch_name=bn,
                )
            return result

        delete_arrays_with_ltss_cleanup._clears_ltss_mn_overrides = True
        Holder.delete_arrays = delete_arrays_with_ltss_cleanup
