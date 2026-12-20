from functools import wraps
import inspect

from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import (
    _selected_input_period,
    get_stored_input,
)
from policyengine_core.periods import period as to_period

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable

_AL_TANF_PRECISION_VARS = frozenset(
    {
        "tanf_gross_earned_income",
        "tanf_gross_unearned_income",
        "al_tanf_countable_earned_income",
        "al_tanf_countable_income",
    }
)


def _recover_annual_f64(values):
    """Recover exact float64 annual cents element-wise when round-trip matches float32."""
    arr = np.asarray(values)
    raw_f64 = arr.astype(np.float64)
    if arr.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == arr, annual_cents, raw_f64)


def _recover_monthly_f64(values):
    """Recover exact float64 monthly cents or annual-cent/12 element-wise from float32."""
    arr = np.asarray(values)
    raw_f64 = arr.astype(np.float64)
    if arr.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == arr
    annual_cents = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    is_annual_cent_div12 = (~is_monthly_cent) & (
        ((annual_cents / MONTHS_IN_YEAR).astype(np.float32) == arr)
        | ((annual_cents.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == arr)
    )
    return where(
        is_monthly_cent,
        monthly_cents,
        where(is_annual_cent_div12, annual_cents / MONTHS_IN_YEAR, raw_f64),
    )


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
    sidecar = getattr(holder, "_al_tanf_exact_f64", None)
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


def _install_al_tanf_precision_hook():
    """Record exact float64/cent monthly inputs for AL TANF monthly input variables.

    Hooks Holder.set_input and Holder.delete_arrays using @wraps (preserving
    existing hook markers), tracks the exact ``branch_name`` Core stores into,
    recovers float32 elements per-element before broadcasting, supports single-,
    multi-month, year, and multi-year allocations via Core's _selected_input_period
    and get_stored_input, invalidates branch dependents when exact values change
    despite float32 collisions, and uses copy-on-write dicts so Holder.clone()
    never shares mutable sidecar state.
    """
    orig_set_input = Holder.set_input
    if not getattr(orig_set_input, "_al_tanf_precision_wrapped", False):

        @wraps(orig_set_input)
        def set_input_with_al_tanf_precision(self, period, array, *args, **kwargs):
            var = getattr(self, "variable", None)
            vname = getattr(var, "name", None)
            is_target = vname in _AL_TANF_PRECISION_VARS
            raw_arr = None
            p_obj = None
            sub_months = None
            pre_existing = None
            prev_visible = None
            bn = kwargs.get("branch_name", args[0] if args else "default")

            if is_target:
                try:
                    p_obj = to_period(period)
                    _, sub_months = _expand_submonths(var, p_obj)
                    if sub_months:
                        raw_arr = _coerce_input_to_exact_f64(array)
                        if raw_arr.ndim == 0:
                            raw_arr = np.full(
                                self.population.count,
                                float(raw_arr),
                                dtype=np.float64,
                            )
                        else:
                            raw_arr = raw_arr.copy()
                        prev_visible = {
                            str(m): _lookup_visible_sidecar_exact(self, m, bn)
                            for m in sub_months
                        }
                        if not (p_obj.unit == MONTH and p_obj.size == 1):
                            # Only count months already owned as supplied inputs by the
                            # destination branch (matching Core's set_input_divide_by_period).
                            pre_existing = {}
                            sidecar_cur = (
                                getattr(self, "_al_tanf_exact_f64", None) or {}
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
                except Exception:
                    raw_arr = None
                    sub_months = None

            result = orig_set_input(self, period, array, *args, **kwargs)

            if raw_arr is not None and p_obj is not None and sub_months:
                try:
                    # Copy-on-write so Holder.clone() never shares mutable state.
                    old_sidecar = getattr(self, "_al_tanf_exact_f64", None)
                    sidecar = dict(old_sidecar) if old_sidecar is not None else {}
                    updated_months = []
                    if p_obj.unit == MONTH and p_obj.size == 1:
                        m = sub_months[0]
                        tol = (
                            2.0
                            * np.spacing(np.abs(raw_arr).astype(np.float32)).astype(
                                np.float64
                            )
                            + 1e-6
                        )
                        sidecar[(bn, str(m))] = (raw_arr, tol)
                        updated_months.append((m, raw_arr))
                    elif pre_existing is not None:
                        unfilled = [m for m in sub_months if str(m) not in pre_existing]
                        if unfilled:
                            k = len(unfilled)
                            existing_sum = np.zeros_like(raw_arr)
                            max_mag = np.abs(raw_arr).copy()
                            all_exact_cents = (
                                np.abs(raw_arr - np.round(raw_arr, 2)) < 1e-9
                            )
                            existing_cents = np.zeros_like(raw_arr)
                            for m_exact in pre_existing.values():
                                existing_sum = existing_sum + m_exact
                                max_mag = np.maximum(max_mag, np.abs(m_exact))
                                all_exact_cents = all_exact_cents & (
                                    np.abs(m_exact - np.round(m_exact, 2)) < 1e-9
                                )
                                existing_cents = existing_cents + np.round(
                                    m_exact * 100.0
                                )
                            max_mag = np.maximum(max_mag, np.abs(existing_sum))
                            rem_cents = np.round(raw_arr * 100.0) - existing_cents
                            per_month_cent = (rem_cents / k) / 100.0
                            per_month_f64 = (raw_arr - existing_sum) / k
                            per_month = where(
                                all_exact_cents, per_month_cent, per_month_f64
                            )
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
                                updated_months.append((m, per_month))
                    self._al_tanf_exact_f64 = sidecar

                    # If exact float64 changed despite a float32 collision on a branch,
                    # Core's _input_unchanged() may have skipped dependent invalidation.
                    sim = getattr(self, "simulation", None)
                    if (
                        sim is not None
                        and getattr(sim, "parent_branch", None) is not None
                        and updated_months
                    ):
                        for m, new_exact in updated_months:
                            prev = (
                                prev_visible.get(str(m))
                                if prev_visible is not None
                                else None
                            )
                            if prev is None or not np.array_equal(prev, new_exact):
                                sim._drop_values_that_may_depend_on(vname, m)
                except Exception:
                    pass

            return result

        set_input_with_al_tanf_precision._al_tanf_precision_wrapped = True
        Holder.set_input = set_input_with_al_tanf_precision

    orig_delete_arrays = Holder.delete_arrays
    if not getattr(orig_delete_arrays, "_al_tanf_precision_delete_wrapped", False):

        @wraps(orig_delete_arrays)
        def delete_arrays_with_al_tanf_precision(
            self, period=None, branch_name="default"
        ):
            result = orig_delete_arrays(self, period=period, branch_name=branch_name)
            sidecar = getattr(self, "_al_tanf_exact_f64", None)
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
                                kp_obj = to_period(k_p)
                                if (
                                    kp_obj.start >= p_del.start
                                    and kp_obj.stop <= p_del.stop
                                ):
                                    continue
                            new_sidecar[k] = v
                    self._al_tanf_exact_f64 = new_sidecar
                except Exception:
                    pass
            return result

        delete_arrays_with_al_tanf_precision._al_tanf_precision_delete_wrapped = True
        Holder.delete_arrays = delete_arrays_with_al_tanf_precision


_install_al_tanf_precision_hook()


def _lookup_exact_monthly_f64_with_bound(entity, variable_name, period, observed):
    """Return (exact_f64, err_bound) for a monthly input variable when consistent."""
    sim = entity.simulation
    holder = sim.get_holder(variable_name)
    sidecar = getattr(holder, "_al_tanf_exact_f64", None)
    fallback = _recover_monthly_f64(observed)
    zero_err = np.zeros(observed.shape, dtype=np.float64)
    if not sidecar:
        return fallback, zero_err

    p_str = str(period)
    raw_f64 = observed.astype(np.float64)
    for bn in sim._get_visible_branch_names():
        if _branch_stored_input(holder, period, bn) is None:
            continue
        entry = sidecar.get((bn, p_str))
        if entry is None:
            return fallback, zero_err
        exact, err_bound = entry
        if exact.shape != observed.shape:
            return fallback, zero_err
        valid = np.abs(exact - raw_f64) <= err_bound
        return where(valid, exact, fallback), where(valid, err_bound, zero_err)
    return fallback, zero_err


def _lookup_exact_monthly_f64(entity, variable_name, period, observed):
    """Return recorded float64 monthly input element-wise when consistent with storage."""
    exact, _ = _lookup_exact_monthly_f64_with_bound(
        entity, variable_name, period, observed
    )
    return exact


def _resolve_var_list(spec, parameters, period):
    """Resolve a variable's adds/subtracts list or parameter-path string."""
    if not spec:
        return []
    if isinstance(spec, (list, tuple)):
        return list(spec)
    if isinstance(spec, str):
        try:
            resolved = parameters(period)
            for part in spec.split("."):
                resolved = resolved[part]
            if isinstance(resolved, (list, tuple)):
                return list(resolved)
        except Exception:
            return None
    return None


def _eval_annual_source_f64(entity, variable_name, year_period, _seen=None):
    """Evaluate a YEAR-defined source in float64, recursively expanding pure adds/subtracts."""
    sim = entity.simulation
    system = sim.tax_benefit_system
    observed = entity(variable_name, year_period)
    fallback = _recover_annual_f64(observed)
    var = system.variables.get(variable_name)
    if var is None or var.entity.key != entity.entity.key:
        return fallback
    if var.is_neutralized:
        return np.zeros(entity.count, dtype=np.float64)
    try:
        if bool(
            sim.tax_benefit_system.parameters(year_period).gov.abolitions[variable_name]
        ):
            return np.zeros(entity.count, dtype=np.float64)
    except Exception:
        pass
    if has_input_for_period(sim, variable_name, year_period):
        return fallback

    seen = _seen or frozenset()
    if (
        variable_name in seen
        or var.defined_for is not None
        or var.calculate_output is not None
        or var.get_formula(year_period) is not None
        or (var.end is not None and str(var.end) < str(year_period.stop))
    ):
        return fallback

    adds_spec = getattr(var, "adds", None)
    subs_spec = getattr(var, "subtracts", None)
    if not adds_spec and not subs_spec:
        return fallback

    adds_list = _resolve_var_list(adds_spec, system.parameters, year_period)
    subs_list = _resolve_var_list(subs_spec, system.parameters, year_period)
    if adds_list is None or subs_list is None:
        return fallback
    all_children = adds_list + subs_list
    if not all_children:
        return fallback
    if not all(
        c in system.variables
        and system.variables[c].entity.key == entity.entity.key
        and system.variables[c].definition_period == YEAR
        and system.variables[c].value_type is float
        for c in all_children
    ):
        return fallback

    next_seen = seen | {variable_name}
    total = np.zeros(entity.count, dtype=np.float64)
    max_abs = np.abs(observed).astype(np.float64)
    for c in adds_list:
        c_val = _eval_annual_source_f64(entity, c, year_period, next_seen)
        total = total + c_val
        max_abs = np.maximum(max_abs, np.abs(c_val))
    for c in subs_list:
        c_val = _eval_annual_source_f64(entity, c, year_period, next_seen)
        total = total - c_val
        max_abs = np.maximum(max_abs, np.abs(c_val))
    tol = (
        max(8, 2 * len(all_children))
        * np.spacing(max_abs.astype(np.float32)).astype(np.float64)
        + 1e-3
    )
    valid = np.abs(total - observed.astype(np.float64)) <= tol
    return where(valid, total, fallback)


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income or expense in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.entity.key != entity.entity.key:
        return entity(variable_name, period).astype(np.float64)
    if var.definition_period == YEAR:
        annual = _eval_annual_source_f64(entity, variable_name, period.this_year)
        if var.quantity_type == STOCK:
            return annual
        return annual / MONTHS_IN_YEAR
    if var.definition_period == MONTH:
        return _recover_monthly_f64(entity(variable_name, period))
    return entity(variable_name, period).astype(np.float64)


class _Float64PersonProxy:
    """Read-only proxy supplying exact float64 monthly source values to custom reforms."""

    def __init__(self, person, target_var=None):
        self._person = person
        self._target_var = target_var

    def __call__(self, variable_name, period, options=None, *args, **kwargs):
        if args or kwargs:
            return self._person(variable_name, period, options, *args, **kwargs)
        opts = list(options) if options is not None else None
        if opts is not None and opts not in ([], [DIVIDE]):
            return self._person(variable_name, period, options)

        var = self._person.simulation.tax_benefit_system.variables.get(variable_name)
        if var is not None and var.value_type is float:
            p = to_period(period)
            if p.unit == MONTH and p.size == 1:
                if var.definition_period == YEAR:
                    annual = _eval_annual_source_f64(
                        self._person, variable_name, p.this_year
                    )
                    if opts == [DIVIDE]:
                        return annual / MONTHS_IN_YEAR
                    if var.quantity_type == STOCK:
                        return annual
                    return annual / MONTHS_IN_YEAR
                if variable_name == self._target_var:
                    return self._person(variable_name, period).astype(np.float64)
                return _recover_monthly_f64(self._person(variable_name, period))
            if p.unit == YEAR and p.size == 1 and var.definition_period == YEAR:
                return _eval_annual_source_f64(self._person, variable_name, period)
        if options is not None:
            return self._person(variable_name, period, options)
        return self._person(variable_name, period)

    def __getattr__(self, name):
        return getattr(self._person, name)


def _call_reform_formula(formula, proxy, period, parameters):
    """Invoke a 2-arg or 3-arg Core variable formula on the float64 proxy."""
    sig = inspect.signature(formula)
    positional = [
        p
        for p in sig.parameters.values()
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    has_varargs = any(
        p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values()
    )
    if not has_varargs and len(positional) == 2:
        return formula(proxy, period)
    return formula(proxy, period, parameters)


def _reformed_person_var_f64(person, period, parameters, variable_name, monthly_obs):
    """Preserve source precision under custom reforms of a person monthly income variable."""
    system = person.simulation.tax_benefit_system
    var = system.variables[variable_name]
    if var.is_neutralized:
        return np.zeros(person.count, dtype=np.float64)
    try:
        if bool(parameters(period).gov.abolitions[variable_name]):
            return np.zeros(person.count, dtype=np.float64)
    except Exception:
        pass

    fallback = _recover_monthly_f64(monthly_obs)

    # Pure adds-only replacement variable (list/tuple or parameter-path string):
    adds_list = _resolve_var_list(getattr(var, "adds", None), parameters, period)
    if (
        adds_list
        and not getattr(var, "subtracts", None)
        and var.defined_for is None
        and var.calculate_output is None
        and var.end is None
        and not getattr(var, "formulas", None)
        and all(
            s in system.variables
            and system.variables[s].entity.key == person.entity.key
            for s in adds_list
        )
    ):
        total_f64 = np.zeros(person.count, dtype=np.float64)
        for s in adds_list:
            total_f64 = total_f64 + _monthly_exact_f64(person, s, period)
        tol = 2.0 * np.spacing(np.abs(monthly_obs)).astype(np.float64) + 1e-4
        valid = np.abs(total_f64 - monthly_obs.astype(np.float64)) <= tol
        return where(valid, total_f64, fallback)

    # Formula-based replacement (2-arg or 3-arg, including formulas using add()):
    formula = var.get_formula(period)
    if formula is not None:
        try:
            proxy = _Float64PersonProxy(person, target_var=variable_name)
            raw_eval = np.asarray(
                _call_reform_formula(formula, proxy, period, parameters),
                dtype=np.float64,
            )
            if raw_eval.ndim == 0:
                raw_eval = np.full(person.count, float(raw_eval), dtype=np.float64)
            if raw_eval.shape == monthly_obs.shape:
                if var.defined_for is not None:
                    raw_eval = where(monthly_obs == 0, 0.0, raw_eval)
                tol = 2.0 * np.spacing(np.abs(monthly_obs)).astype(np.float64) + 1e-4
                valid = np.abs(raw_eval - monthly_obs.astype(np.float64)) <= tol
                return where(valid, raw_eval, fallback)
        except Exception:
            pass

    return fallback


def _compute_al_tanf_countable_earned_f64_with_bound(spm_unit, period, parameters):
    """Compute Alabama TANF countable earned income in float64 plus consistency bound."""
    p = parameters(period).gov.states.al.dhs.tanf.income
    person = spm_unit.members
    # Read tanf_gross_earned_income unconditionally so Core tracks the
    # dependency for branch invalidation when a branch overrides it.
    monthly_gross = person("tanf_gross_earned_income", period)
    person_err = np.zeros(person.count, dtype=np.float64)
    if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
        person_gross_clean, person_err = _lookup_exact_monthly_f64_with_bound(
            person, "tanf_gross_earned_income", period, monthly_gross
        )
    elif reform_changed_variable(
        person.simulation.tax_benefit_system,
        "tanf_gross_earned_income",
        period,
    ):
        person_gross_clean = _reformed_person_var_f64(
            person, period, parameters, "tanf_gross_earned_income", monthly_gross
        )
    else:
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        person_gross_clean = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            person_gross_clean = person_gross_clean + _monthly_exact_f64(
                person, source, period
            )
    raw_work_expense = person_gross_clean * float(p.work_expense_rate)
    person_work_expense = (
        np.sign(raw_work_expense)
        * np.floor(np.round(np.abs(raw_work_expense) * 100, 6) + 0.5)
        / 100
    )
    gross_earned = spm_unit.sum(person_gross_clean)
    work_expense = spm_unit.sum(person_work_expense)
    childcare_expenses = _monthly_exact_f64(spm_unit, "childcare_expenses", period)
    adult_care_expenses = spm_unit.sum(
        _monthly_exact_f64(person, "care_expenses", period)
    )
    countable = max_(
        gross_earned - work_expense - childcare_expenses - adult_care_expenses,
        0.0,
    )
    unit_err = spm_unit.sum(person_err) * (1.0 + float(p.work_expense_rate)) + 0.01 * (
        spm_unit.sum(person_err > 0)
    )
    return countable, unit_err


def _compute_al_tanf_countable_earned_f64(spm_unit, period, parameters):
    """Compute Alabama TANF countable earned income in float64."""
    countable, _ = _compute_al_tanf_countable_earned_f64_with_bound(
        spm_unit, period, parameters
    )
    return countable


def _compute_tanf_unearned_f64_with_bound(spm_unit, period, parameters):
    """Compute SPM-unit TANF gross unearned income in float64 plus consistency bound."""
    person = spm_unit.members
    sim = person.simulation
    person_unearned_obs = person("tanf_gross_unearned_income", period)
    if has_input_for_period(sim, "tanf_gross_unearned_income", period):
        person_unearned, person_err = _lookup_exact_monthly_f64_with_bound(
            person, "tanf_gross_unearned_income", period, person_unearned_obs
        )
        return spm_unit.sum(person_unearned), spm_unit.sum(person_err)
    if reform_changed_variable(
        sim.tax_benefit_system, "tanf_gross_unearned_income", period
    ):
        person_unearned = _reformed_person_var_f64(
            person,
            period,
            parameters,
            "tanf_gross_unearned_income",
            person_unearned_obs,
        )
        return spm_unit.sum(person_unearned), np.zeros(spm_unit.count, dtype=np.float64)

    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    person_unearned = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        if source in sim.tax_benefit_system.variables:
            person_unearned = person_unearned + _monthly_exact_f64(
                person, source, period
            )
    observed = spm_unit.sum(person_unearned_obs)
    fallback = spm_unit.sum(_recover_monthly_f64(person_unearned_obs))
    unit_unearned = spm_unit.sum(person_unearned)
    tol = 8.0 * np.spacing(np.abs(observed)).astype(np.float64) + 1e-3
    valid = np.abs(unit_unearned - observed.astype(np.float64)) <= tol
    return where(valid, unit_unearned, fallback), np.zeros(
        spm_unit.count, dtype=np.float64
    )


def _compute_tanf_unearned_f64(spm_unit, period, parameters):
    """Compute SPM-unit TANF gross unearned income in float64, recovering per person."""
    unearned, _ = _compute_tanf_unearned_f64_with_bound(spm_unit, period, parameters)
    return unearned


class al_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable earned income"
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=24",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        return _compute_al_tanf_countable_earned_f64(spm_unit, period, parameters)
