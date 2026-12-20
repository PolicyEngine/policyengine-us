from contextvars import ContextVar
from decimal import Decimal
from functools import wraps

from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import (
    _selected_input_period,
    get_stored_input,
)
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)

# Unique-cent float32 threshold (2^17 = $131,072): above this magnitude float32
# ULP exceeds $0.01, so component expansion uses recorded sidecar values or guards per row.
_UNIQUE_CENT_LIMIT = 131_072.0

# Skip sidecar allocation on huge microsimulation dataset populations to avoid
# duplicating multi-year dataset arrays in memory.
_SIDECAR_MAX_POP_COUNT = 10_000

_ACTIVE_EXACT_BUFFER: ContextVar[dict | None] = ContextVar(
    "_id_tafi_active_exact_buffer", default=None
)


def _recover_annual_f64(values):
    """Recover exact float64 annual cents only when round-trip matches float32."""
    arr = np.asarray(values)
    raw_f64 = arr.astype(np.float64)
    if arr.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == arr, annual_cents, raw_f64)


def _coerce_input_to_exact_f64(array):
    """Convert raw input to float64 while recovering any float32 elements per-element."""
    if isinstance(array, np.float32):
        return _recover_annual_f64(array)
    if isinstance(array, np.ndarray):
        if array.dtype == np.float32:
            return _recover_annual_f64(array)
        if array.dtype == object:
            return np.asarray(
                [_coerce_input_to_exact_f64(el) for el in array.tolist()],
                dtype=np.float64,
            )
        return array.astype(np.float64)
    if isinstance(array, (list, tuple)):
        return np.asarray(
            [
                float(_recover_annual_f64(el))
                if isinstance(el, np.float32)
                else (
                    _coerce_input_to_exact_f64(el)
                    if isinstance(el, (list, tuple, np.ndarray))
                    else float(el)
                )
                for el in array
            ],
            dtype=np.float64,
        )
    arr0 = np.asarray(array)
    if arr0.dtype == np.float32:
        return _recover_annual_f64(arr0)
    return arr0.astype(np.float64)


def _branch_stored_input(holder, period, branch_name):
    """Return the supplied input owned by ``branch_name`` (never a calculated cache)."""
    return get_stored_input(holder, period, branch_name)


def _lookup_visible_sidecar_exact(holder, period, branch_name):
    """Return the currently visible exact float64 array for ``period`` if recorded."""
    sidecar = getattr(holder, "_id_tafi_exact_f64", None)
    if not sidecar:
        return None
    sim = getattr(holder, "simulation", None)
    visible = (
        sim._get_visible_branch_names()
        if sim is not None and hasattr(sim, "_get_visible_branch_names")
        else [branch_name]
    )
    if branch_name not in visible:
        visible = [branch_name, *visible]
    p_str = str(period)
    for bn in visible:
        if _branch_stored_input(holder, period, bn) is not None:
            entry = sidecar.get((bn, p_str))
            return entry[0] if entry is not None else None
    return None


def _expand_submonths(variable, period):
    """Return the list of monthly subperiods written by Core for ``period``."""
    selected = _selected_input_period(variable, period)
    stop = selected.stop
    sub = period.start.period(MONTH)
    months = []
    while sub.start <= stop:
        months.append(sub)
        sub = sub.offset(1, MONTH)
    return selected, months


def _divide_remaining_exact(raw_arr, pre_existing_list, k):
    """Compute (raw_arr - sum(pre_existing)) / k without decimal-to-binary drift."""
    if len(raw_arr) <= 1024:
        out = np.empty_like(raw_arr, dtype=np.float64)
        k_dec = Decimal(k)
        for i in range(len(raw_arr)):
            total_dec = Decimal(str(float(raw_arr[i])))
            for m_arr in pre_existing_list:
                total_dec -= Decimal(str(float(m_arr[i])))
            out[i] = float(total_dec / k_dec)
        return out
    existing_sum = np.zeros_like(raw_arr)
    for m_arr in pre_existing_list:
        existing_sum = existing_sum + m_arr
    return (raw_arr - existing_sum) / k


def _install_id_tafi_precision_hooks():
    """Preserve exact float64 inputs across SimulationBuilder, Holder.set_input, and delete_arrays.

    - Hooks SimulationBuilder.add_variable_value and finalize_variables_init so
      situation float inputs (including explicit subminimum $9.9999996, annual
      values above $131,072, and eternal float sources) are captured in float64
      before Core narrows monthly/annual/eternal buffers to float32.
    - Hooks Holder.set_input using Core's get_stored_input and _selected_input_period
      so cached calculations are never mistaken for supplied inputs, date selectors
      (e.g. 2026-02-01) and multi-year allocations (year:2026:2) work identically to
      Core, exact Decimal subtraction prevents fractional-cent drift, and branch
      dependents are invalidated whenever exact float64 changes despite a float32
      collision.
    - Hooks Holder.delete_arrays so deleted inputs clear their sidecar records.
    """
    orig_add_val = SimulationBuilder.add_variable_value
    if not getattr(orig_add_val, "_id_tafi_builder_add_wrapped", False):

        @wraps(orig_add_val)
        def add_variable_value_with_precision(
            self, entity, variable, instance_index, instance_id, period_str, value
        ):
            result = orig_add_val(
                self, entity, variable, instance_index, instance_id, period_str, value
            )
            if variable.value_type is float and value is not None:
                try:
                    var_buf = self.input_buffer.get(variable.name)
                    if var_buf:
                        key = (
                            "ETERNITY"
                            if variable.definition_period == ETERNITY
                            else str(to_period(period_str))
                        )
                        if key in var_buf:
                            exact_all = getattr(self, "_id_tafi_exact_buffer", None)
                            if exact_all is None:
                                exact_all = {}
                                self._id_tafi_exact_buffer = exact_all
                            var_exact = exact_all.setdefault(variable.name, {})
                            base_arr = var_buf[key]
                            if (
                                key not in var_exact
                                or var_exact[key].shape != base_arr.shape
                            ):
                                var_exact[key] = base_arr.astype(np.float64).copy()
                            var_exact[key][instance_index] = float(
                                _coerce_input_to_exact_f64(value)
                            )
                except Exception:
                    pass
            return result

        add_variable_value_with_precision._id_tafi_builder_add_wrapped = True
        SimulationBuilder.add_variable_value = add_variable_value_with_precision

    orig_finalize = SimulationBuilder.finalize_variables_init
    if not getattr(orig_finalize, "_id_tafi_builder_finalize_wrapped", False):

        @wraps(orig_finalize)
        def finalize_variables_init_with_precision(self, population):
            exact_buf = getattr(self, "_id_tafi_exact_buffer", None)
            if exact_buf:
                token = _ACTIVE_EXACT_BUFFER.set(exact_buf)
                try:
                    return orig_finalize(self, population)
                finally:
                    _ACTIVE_EXACT_BUFFER.reset(token)
            return orig_finalize(self, population)

        finalize_variables_init_with_precision._id_tafi_builder_finalize_wrapped = True
        SimulationBuilder.finalize_variables_init = (
            finalize_variables_init_with_precision
        )

    orig_set_input = Holder.set_input
    if not getattr(orig_set_input, "_id_tafi_precision_wrapped", False):

        @wraps(orig_set_input)
        def set_input_with_id_tafi_precision(self, period, array, *args, **kwargs):
            var = getattr(self, "variable", None)
            sim = getattr(self, "simulation", None)
            def_p = getattr(var, "definition_period", None)
            is_target = (
                var is not None
                and var.value_type is float
                and def_p in (MONTH, YEAR, ETERNITY)
                and (
                    def_p == MONTH
                    or (
                        self.population.count <= _SIDECAR_MAX_POP_COUNT
                        and not getattr(sim, "is_over_dataset", False)
                    )
                )
            )
            raw_arr = None
            p_obj = None
            sub_months = None
            pre_existing = None
            prev_visible = None
            bn = kwargs.get("branch_name", args[0] if args else "default")

            if is_target:
                try:
                    p_obj = to_period(period)
                    vname = var.name
                    # Check if SimulationBuilder captured pre-narrowing float64 values.
                    exact_from_builder = None
                    active_buf = _ACTIVE_EXACT_BUFFER.get()
                    if active_buf is not None:
                        var_exact = active_buf.get(vname)
                        if var_exact:
                            bkey = "ETERNITY" if def_p == ETERNITY else str(p_obj)
                            candidate = var_exact.get(bkey)
                            if (
                                candidate is not None
                                and len(candidate) > 0
                                and self.population.count % len(candidate) == 0
                            ):
                                tiled = np.tile(
                                    candidate, self.population.count // len(candidate)
                                )
                                arr_f32 = np.asarray(array, dtype=np.float32)
                                if tiled.shape == arr_f32.shape and np.array_equal(
                                    tiled.astype(np.float32), arr_f32
                                ):
                                    exact_from_builder = tiled.copy()

                    if exact_from_builder is not None:
                        raw_arr = exact_from_builder
                    else:
                        raw_arr = _coerce_input_to_exact_f64(array)
                        if raw_arr.ndim == 0:
                            raw_arr = np.full(
                                self.population.count,
                                float(raw_arr),
                                dtype=np.float64,
                            )
                        else:
                            raw_arr = raw_arr.copy()

                    if def_p == MONTH:
                        _, sub_months = _expand_submonths(var, p_obj)
                        if sub_months:
                            prev_visible = {
                                str(m): _lookup_visible_sidecar_exact(self, m, bn)
                                for m in sub_months
                            }
                            if not (
                                (p_obj.unit == MONTH and p_obj.size == 1)
                                or (p_obj.unit == DAY and p_obj.size == 1)
                            ):
                                pre_existing = {}
                                sidecar_cur = (
                                    getattr(self, "_id_tafi_exact_f64", None) or {}
                                )
                                for m in sub_months:
                                    m_raw = _branch_stored_input(self, m, bn)
                                    if m_raw is not None:
                                        m_str = str(m)
                                        entry = sidecar_cur.get((bn, m_str))
                                        if entry is not None:
                                            m_exact, _ = entry
                                        else:
                                            m_exact = _recover_annual_f64(m_raw)
                                        pre_existing[m_str] = m_exact
                    elif def_p == YEAR and p_obj.unit == YEAR and p_obj.size == 1:
                        prev_visible = {
                            str(p_obj): _lookup_visible_sidecar_exact(self, p_obj, bn)
                        }
                    elif def_p == ETERNITY:
                        et_p = to_period("ETERNITY")
                        prev_visible = {
                            "ETERNITY": _lookup_visible_sidecar_exact(self, et_p, bn)
                        }
                    else:
                        raw_arr = None
                except Exception:
                    raw_arr = None
                    sub_months = None

            result = orig_set_input(self, period, array, *args, **kwargs)

            if raw_arr is not None and p_obj is not None:
                try:
                    # Copy-on-write so Holder.clone() never shares mutable sidecar state.
                    old_sidecar = getattr(self, "_id_tafi_exact_f64", None)
                    sidecar = dict(old_sidecar) if old_sidecar is not None else {}
                    updated_periods = []
                    if def_p == MONTH and sub_months:
                        if (p_obj.unit == MONTH and p_obj.size == 1) or (
                            p_obj.unit == DAY and p_obj.size == 1
                        ):
                            m = sub_months[0]
                            tol = (
                                2.0
                                * np.spacing(np.abs(raw_arr).astype(np.float32)).astype(
                                    np.float64
                                )
                                + 1e-6
                            )
                            sidecar[(bn, str(m))] = (raw_arr, tol)
                            updated_periods.append((m, raw_arr))
                        elif pre_existing is not None:
                            unfilled = [
                                m for m in sub_months if str(m) not in pre_existing
                            ]
                            if unfilled:
                                k = len(unfilled)
                                pre_vals = list(pre_existing.values())
                                per_month = _divide_remaining_exact(
                                    raw_arr, pre_vals, k
                                )
                                existing_sum = np.zeros_like(raw_arr)
                                max_mag = np.abs(raw_arr).copy()
                                for m_exact in pre_vals:
                                    existing_sum = existing_sum + m_exact
                                    max_mag = np.maximum(max_mag, np.abs(m_exact))
                                max_mag = np.maximum(max_mag, np.abs(existing_sum))
                                mag_ulp = np.spacing(max_mag.astype(np.float32)).astype(
                                    np.float64
                                )
                                month_ulp = np.spacing(
                                    np.abs(per_month).astype(np.float32)
                                ).astype(np.float64)
                                err_bound = (
                                    2.0 * (len(pre_existing) + 2) * mag_ulp / k
                                    + 4.0 * month_ulp
                                    + 1e-4
                                )
                                for m in unfilled:
                                    sidecar[(bn, str(m))] = (per_month, err_bound)
                                    updated_periods.append((m, per_month))
                    elif def_p == YEAR and p_obj.unit == YEAR and p_obj.size == 1:
                        tol = (
                            2.0
                            * np.spacing(np.abs(raw_arr).astype(np.float32)).astype(
                                np.float64
                            )
                            + 1e-6
                        )
                        sidecar[(bn, str(p_obj))] = (raw_arr, tol)
                        updated_periods.append((p_obj, raw_arr))
                    elif def_p == ETERNITY:
                        et_p = to_period("ETERNITY")
                        tol = (
                            2.0
                            * np.spacing(np.abs(raw_arr).astype(np.float32)).astype(
                                np.float64
                            )
                            + 1e-6
                        )
                        sidecar[(bn, "ETERNITY")] = (raw_arr, tol)
                        updated_periods.append((et_p, raw_arr))

                    self._id_tafi_exact_f64 = sidecar

                    # Invalidate branch dependents whenever exact float64 changed despite
                    # Core considering the float32 stored array unchanged.
                    if (
                        sim is not None
                        and getattr(sim, "parent_branch", None) is not None
                        and updated_periods
                    ):
                        for p_upd, new_exact in updated_periods:
                            prev = (
                                prev_visible.get(str(p_upd))
                                if prev_visible is not None
                                else None
                            )
                            if prev is None or not np.array_equal(prev, new_exact):
                                sim._drop_values_that_may_depend_on(var.name, p_upd)
                except Exception:
                    pass

            return result

        set_input_with_id_tafi_precision._id_tafi_precision_wrapped = True
        Holder.set_input = set_input_with_id_tafi_precision

    orig_delete_arrays = Holder.delete_arrays
    if not getattr(orig_delete_arrays, "_id_tafi_precision_delete_wrapped", False):

        @wraps(orig_delete_arrays)
        def delete_arrays_with_id_tafi_precision(
            self, period=None, branch_name="default"
        ):
            result = orig_delete_arrays(self, period=period, branch_name=branch_name)
            sidecar = getattr(self, "_id_tafi_exact_f64", None)
            if sidecar:
                try:
                    if period is None:
                        new_sidecar = {
                            k: v for k, v in sidecar.items() if k[0] != branch_name
                        }
                    else:
                        p_del = to_period(period)
                        new_sidecar = {}
                        for k, v in sidecar.items():
                            k_bn, k_p = k
                            if k_bn == branch_name:
                                if k_p == "ETERNITY" or str(p_del) == "ETERNITY":
                                    if k_p == str(p_del):
                                        continue
                                else:
                                    kp_obj = to_period(k_p)
                                    if (
                                        kp_obj.start >= p_del.start
                                        and kp_obj.stop <= p_del.stop
                                    ):
                                        continue
                            new_sidecar[k] = v
                    self._id_tafi_exact_f64 = new_sidecar
                except Exception:
                    pass
            return result

        delete_arrays_with_id_tafi_precision._id_tafi_precision_delete_wrapped = True
        Holder.delete_arrays = delete_arrays_with_id_tafi_precision


_install_id_tafi_precision_hooks()


def _lookup_sidecar_exact(entity, variable_name, period, observed, fallback):
    """Look up recorded exact float64 input for ``period`` across visible branches."""
    sim = entity.simulation
    holder = sim.get_holder(variable_name)
    sidecar = getattr(holder, "_id_tafi_exact_f64", None)
    if not sidecar:
        return fallback, np.zeros(observed.shape, dtype=bool)
    p_obj = to_period(period)
    p_str = str(p_obj)
    raw_f64 = observed.astype(np.float64)
    for bn in sim._get_visible_branch_names():
        if _branch_stored_input(holder, p_obj, bn) is None:
            continue
        entry = sidecar.get((bn, p_str))
        if entry is not None:
            exact, err_bound = entry
            if exact.shape == observed.shape:
                valid = np.abs(exact - raw_f64) <= err_bound
                return where(valid, exact, fallback), valid
        break
    return fallback, np.zeros(observed.shape, dtype=bool)


def _recover_monthly_f64(values, entity=None, variable_name=None, period=None):
    """Recover exact float64 monthly value from sidecar (when input) or float32 round-trip."""
    fallback = _recover_monthly_roundtrip_f64(values)
    if entity is not None and variable_name is not None and period is not None:
        sim = entity.simulation
        var = sim.tax_benefit_system.variables.get(variable_name)
        if (
            var is not None
            and var.definition_period == MONTH
            and has_input_for_period(sim, variable_name, period)
        ):
            exact, _ = _lookup_sidecar_exact(
                entity, variable_name, period, values, fallback
            )
            return exact
    return fallback


def _recover_monthly_roundtrip_f64(values):
    """Recover exact monthly cents or /12 annual cents only on exact float32 round-trip."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    a12 = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    m12 = (~is_monthly_cent) & (
        ((a12 / MONTHS_IN_YEAR).astype(np.float32) == values)
        | ((a12.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == values)
    )
    return where(
        is_monthly_cent,
        monthly_cents,
        where(m12, a12 / MONTHS_IN_YEAR, raw_f64),
    )


def _recover_eternal_f64(values, entity, variable_name):
    """Recover exact float64 for an ETERNITY source via sidecar or exact cent round-trip."""
    fallback = _recover_annual_f64(values)
    exact, _ = _lookup_sidecar_exact(
        entity, variable_name, to_period("ETERNITY"), values, fallback
    )
    return exact


def _eval_annual_source_f64(entity, source, year, _depth=0):
    """Evaluate a YEAR source in float64, using sidecar inputs and expanding pure adds."""
    raw = entity(source, year)
    sim = entity.simulation
    system = sim.tax_benefit_system
    var = system.variables[source]
    recovered_raw = _recover_annual_f64(raw)
    if has_input_for_period(sim, source, year):
        exact, _ = _lookup_sidecar_exact(entity, source, year, raw, recovered_raw)
        return exact
    if (
        _depth >= 3
        or not isinstance(var.adds, (list, tuple))
        or len(var.adds) == 0
        or bool(getattr(var, "subtracts", None))
        or var.defined_for is not None
        or var.calculate_output is not None
        or var.end is not None
        or getattr(var, "formulas", None)
        or reform_changed_variable(system, source, year)
    ):
        return recovered_raw

    person_key = sim.populations["person"].entity.key
    if not all(
        s in system.variables
        and system.variables[s].definition_period == YEAR
        and (
            system.variables[s].entity.key == entity.entity.key
            or (
                entity.entity.key != person_key
                and system.variables[s].entity.key == person_key
            )
        )
        for s in var.adds
    ):
        return recovered_raw

    total = np.zeros(entity.count, dtype=np.float64)
    all_exact = np.ones(entity.count, dtype=bool)
    for sub in var.adds:
        sub_var = system.variables[sub]
        if sub_var.entity.key == entity.entity.key:
            sv = _eval_annual_source_f64(entity, sub, year, _depth + 1)
            _, from_sc = _lookup_sidecar_exact(entity, sub, year, entity(sub, year), sv)
            all_exact = all_exact & (from_sc | (np.abs(sv) < _UNIQUE_CENT_LIMIT))
            total = total + sv
        else:
            # Group aggregate summing a person-level YEAR variable (e.g. tax_unit_social_security).
            person_pop = sim.populations[person_key]
            pv = _eval_annual_source_f64(person_pop, sub, year, _depth + 1)
            _, from_sc = _lookup_sidecar_exact(
                person_pop, sub, year, person_pop(sub, year), pv
            )
            all_exact = all_exact & entity.all(
                from_sc | (np.abs(pv) < _UNIQUE_CENT_LIMIT)
            )
            total = total + entity.sum(pv)
    return where(all_exact, total, recovered_raw)


def _resolve_param_path(system_parameters, path, period):
    """Resolve arbitrary Core parameter paths (including indexed brackets) via Core's resolver."""
    param = get_parameter(system_parameters, path)
    return float(param(period.start))


def _sum_sources_for_unit_f64(spm_unit, period, parameters, sources, exempt_mask=None):
    """Sum arbitrary TANF income sources (person, group, stock, flow, eternity, or parameter) in float64."""
    person = spm_unit.members
    sim = spm_unit.simulation
    system = sim.tax_benefit_system
    year = period.this_year
    annual_flow_total = np.zeros(spm_unit.count, dtype=np.float64)
    annual_abs_scale = np.zeros(spm_unit.count, dtype=np.float64)
    monthly_total = np.zeros(spm_unit.count, dtype=np.float64)
    monthly_abs_scale = np.zeros(spm_unit.count, dtype=np.float64)

    def _apply_mask_and_sum(person_arr):
        if exempt_mask is not None:
            person_arr = where(exempt_mask, 0.0, person_arr)
        return spm_unit.sum(person_arr), spm_unit.sum(np.abs(person_arr))

    for source in sources:
        if source not in system.variables:
            # Core supports arbitrary parameter paths (including indexed brackets)
            # inside `adds` lists, evaluated per person on Person-entity aggregates.
            param_val = _resolve_param_path(system.parameters, source, period)
            person_arr = np.full(person.count, param_val, dtype=np.float64)
            unit_sum, unit_abs = _apply_mask_and_sum(person_arr)
            monthly_total = monthly_total + unit_sum
            monthly_abs_scale = monthly_abs_scale + unit_abs
            continue

        var = system.variables[source]
        def_period = var.definition_period
        is_year = def_period == YEAR
        is_month = def_period == MONTH
        is_eternity = def_period == ETERNITY
        is_stock = var.quantity_type == STOCK

        if var.entity.key == person.entity.key:
            if is_year:
                person_arr = _eval_annual_source_f64(person, source, year)
            elif is_month:
                person_arr = _recover_monthly_f64(
                    person(source, period), person, source, period
                )
            elif is_eternity:
                person_arr = _recover_eternal_f64(
                    person(source, period), person, source
                )
            else:
                person_arr = person(source, period).astype(np.float64)
        else:
            # Recover amounts on the owning group population before projecting to person.
            group_pop = sim.populations[var.entity.key]
            group_proj = (
                spm_unit
                if var.entity.key == spm_unit.entity.key
                else getattr(person, var.entity.key)
            )
            if is_year:
                group_arr = _eval_annual_source_f64(group_pop, source, year)
                person_arr = group_proj.project(group_arr)
            elif is_month:
                group_arr = _recover_monthly_f64(
                    group_pop(source, period), group_pop, source, period
                )
                person_arr = group_proj.project(group_arr)
            elif is_eternity:
                group_arr = _recover_eternal_f64(
                    group_pop(source, period), group_pop, source
                )
                person_arr = group_proj.project(group_arr)
            else:
                person_arr = group_proj(source, period).astype(np.float64)

        unit_sum, unit_abs = _apply_mask_and_sum(person_arr)
        if is_year and not is_stock:
            annual_flow_total = annual_flow_total + unit_sum
            annual_abs_scale = annual_abs_scale + unit_abs
        else:
            monthly_total = monthly_total + unit_sum
            monthly_abs_scale = monthly_abs_scale + unit_abs

    # Snap float64 cancellation residue (e.g. offsetting +$190,000.02 and -$190,000.02)
    # to exact 0.0 without perturbing any genuine non-zero dollar/sub-cent net amount.
    annual_flow_total = where(
        np.abs(annual_flow_total) <= 64.0 * np.spacing(annual_abs_scale),
        0.0,
        annual_flow_total,
    )
    total = annual_flow_total / MONTHS_IN_YEAR + monthly_total
    total_scale = annual_abs_scale / MONTHS_IN_YEAR + monthly_abs_scale
    return where(np.abs(total) <= 64.0 * np.spacing(total_scale), 0.0, total)


def _age_eligible_dependent_child(person, period):
    year = period.this_year
    # Use age_in_month so explicit monthly_age overrides govern both current
    # (IDAPA 16.03.08.010.06) and historical (.010.07) student-earnings cutoffs.
    age = person("age_in_month", period)
    if str(period.start) >= "2019-04-11":
        # IDAPA 16.03.08.010.07 (4-11-19; renumbered .06 on 3-17-22): under 18.
        return age < 18
    # Historical IDAPA 16.03.08.010.07 (3-30-01 through 4-10-19): under 18,
    # or under 19 (including fractional ages 18.x) attending secondary school
    # full time. is_in_k12_nonpublic_school explicitly denotes full-time K-12.
    return (age < 18) | (
        (age < 19)
        & person("is_in_secondary_school", year)
        & (
            person("is_full_time_student", year)
            | person("is_in_k12_nonpublic_school", year)
        )
    )


def _countable_earned_income_f64(spm_unit, period, parameters):
    p = parameters(period).gov.states.id.tafi.income.earned
    person = spm_unit.members
    year = period.this_year
    age_eligible_child = _age_eligible_dependent_child(person, period)
    attends_school = (
        person("is_in_k12_school", year)
        | person("is_in_k12_nonpublic_school", year)
        | person("is_in_secondary_school", year)
        | person("is_full_time_student", year)
        | person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("four_year_college_student", year)
        | person("technical_institution_student", year)
    )
    # IDAPA 16.03.08.127: marriage removes dependent-child status permanently,
    # and subsequent separation, divorce, or widowhood does not restore it.
    filing_status = person.tax_unit("filing_status", year)
    files_married_or_surviving = (
        person("is_tax_unit_head_or_spouse", year) | (person.tax_unit.nb_persons() == 1)
    ) & (
        (filing_status == FilingStatus.SEPARATE)
        | (filing_status == FilingStatus.JOINT)
        | (filing_status == FilingStatus.SURVIVING_SPOUSE)
    )
    divorce_year = person("divorce_year", year)
    divorce_year_default = person.simulation.tax_benefit_system.variables[
        "divorce_year"
    ].default_value
    is_divorced = (divorce_year != divorce_year_default) & (
        divorce_year <= period.start.year
    )
    is_ever_married = (
        (person.marital_unit.nb_persons() >= 2)
        | person("is_tax_unit_spouse", year)
        | person("dependent_lives_with_spouse", year)
        | files_married_or_surviving
        | person("is_separated", year)
        | person("is_separated_under_decree", year)
        | person("is_surviving_spouse", year)
        | person("is_surviving_spouse_of_disabled_veteran", year)
        | is_divorced
    )
    is_potential_dependent = age_eligible_child & ~is_ever_married
    # IDAPA 16.03.08 §§ 126.02, 127–128, 215.03: an unmarried minor parent
    # living in the home of an adult parent/caretaker who heads the household
    # remains a dependent child eligible for the student earnings exclusion,
    # whereas a minor parent heading an assistance unit without an adult
    # household head is not a dependent child.
    is_hh_head = person("is_household_head", year)
    is_known_parent = person("is_parent", year)
    hh_has_adult_or_head = person.household.any(~is_potential_dependent | is_hh_head)
    unit_has_parent_links = spm_unit.project(spm_unit.any(has_parent_ids(person, year)))
    needs_inferred_head = ~hh_has_adult_or_head & ~unit_has_parent_links
    age = person("age_in_month", period)
    oldest = age == spm_unit.project(spm_unit.max(age))
    has_younger_member = age > spm_unit.project(spm_unit.min(age))
    heads_unit = is_hh_head | (
        ~hh_has_adult_or_head
        & (is_known_parent | (needs_inferred_head & oldest & has_younger_member))
    )
    exempt = is_potential_dependent & attends_school & ~heads_unit

    # Read tanf_gross_earned_income unconditionally so Core tracks branch
    # dependencies and honors overrides/reforms/abolitions.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(
        person.simulation, "tanf_gross_earned_income", period
    ) or reform_changed_variable(
        person.simulation.tax_benefit_system, "tanf_gross_earned_income", period
    ):
        gross_earned_unit = spm_unit.sum(
            where(
                exempt,
                0.0,
                _recover_monthly_f64(
                    monthly_gross, person, "tanf_gross_earned_income", period
                ),
            )
        )
    else:
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        gross_earned_unit = _sum_sources_for_unit_f64(
            spm_unit, period, parameters, sources, exempt_mask=exempt
        )

    countable = gross_earned_unit * float(p.countable_rate)
    return where(np.abs(countable) < 1e-10, 0.0, countable)


class id_tafi_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable earned income"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 010.06/.07, 125, 126.02, 127, 128, 215.03 (7-1-98), 252 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=16",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=17",
        "https://adminrules.idaho.gov/rules/2018%20Archive/16/160308.pdf#page=6",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        return _countable_earned_income_f64(spm_unit, period, parameters)
