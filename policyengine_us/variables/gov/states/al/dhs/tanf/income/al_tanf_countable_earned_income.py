from functools import wraps
import inspect

from policyengine_core.holders import Holder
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


def _branch_has_own_input(holder, period, branch_name):
    """Whether ``branch_name`` itself (not an ancestor) owns an input for ``period``."""
    kbp = holder.get_known_branch_periods()
    if isinstance(kbp, dict):
        return period in kbp.get(branch_name, ())
    return (branch_name, period) in kbp


def _get_branch_stored_array(holder, period, branch_name):
    getter = getattr(holder, "_get_array_from_storage", None)
    if getter is not None:
        return getter(period, branch_name)
    return holder.get_array(period)


def _install_al_tanf_precision_hook():
    """Record exact float64/cent monthly inputs for AL TANF monthly input variables.

    Hooks Holder.set_input using @wraps (preserving existing hook markers),
    tracks the exact ``branch_name`` Core stores into (defaulting to "default"),
    recovers float32 scalars before broadcasting, and uses copy-on-write dicts
    so Holder.clone() never shares mutable sidecar state.
    """
    orig_set_input = Holder.set_input
    if getattr(orig_set_input, "_al_tanf_precision_wrapped", False):
        return

    @wraps(orig_set_input)
    def set_input_with_al_tanf_precision(self, period, array, *args, **kwargs):
        var = getattr(self, "variable", None)
        vname = getattr(var, "name", None)
        is_target = vname in _AL_TANF_PRECISION_VARS
        raw_arr = None
        p_obj = None
        pre_existing = None
        bn = kwargs.get("branch_name", args[0] if args else "default")

        if is_target:
            try:
                p_obj = to_period(period)
                if p_obj.unit in (MONTH, YEAR) and p_obj.size == 1:
                    arr0 = np.asarray(array)
                    if arr0.dtype == np.float32:
                        raw_arr = _recover_annual_f64(arr0)
                    else:
                        raw_arr = arr0.astype(np.float64)
                    if raw_arr.ndim == 0:
                        raw_arr = np.full(
                            self.population.count,
                            float(raw_arr),
                            dtype=np.float64,
                        )
                    else:
                        raw_arr = raw_arr.copy()
                    if p_obj.unit == YEAR:
                        # Only count months already owned by the destination
                        # branch (matching Core's set_input_divide_by_period).
                        pre_existing = {}
                        sidecar_cur = getattr(self, "_al_tanf_exact_f64", None) or {}
                        for m in p_obj.get_subperiods(MONTH):
                            if _branch_has_own_input(self, m, bn):
                                m_str = str(m)
                                entry = sidecar_cur.get((bn, m_str))
                                if entry is not None:
                                    m_exact, _ = entry
                                else:
                                    m_raw = _get_branch_stored_array(self, m, bn)
                                    m_exact = (
                                        _recover_annual_f64(m_raw)
                                        if m_raw is not None
                                        else np.zeros_like(raw_arr)
                                    )
                                pre_existing[m_str] = m_exact
            except Exception:
                raw_arr = None

        result = orig_set_input(self, period, array, *args, **kwargs)

        if raw_arr is not None and p_obj is not None:
            try:
                # Copy-on-write so Holder.clone() never shares mutable state.
                old_sidecar = getattr(self, "_al_tanf_exact_f64", None)
                sidecar = dict(old_sidecar) if old_sidecar is not None else {}
                if p_obj.unit == MONTH:
                    tol = (
                        2.0
                        * np.spacing(np.abs(raw_arr).astype(np.float32)).astype(
                            np.float64
                        )
                        + 1e-6
                    )
                    sidecar[(bn, str(p_obj))] = (raw_arr, tol)
                elif p_obj.unit == YEAR and pre_existing is not None:
                    unfilled = [
                        m
                        for m in p_obj.get_subperiods(MONTH)
                        if str(m) not in pre_existing
                    ]
                    if unfilled:
                        k = len(unfilled)
                        existing_sum = np.zeros_like(raw_arr)
                        existing_err = np.zeros_like(raw_arr)
                        all_exact_cents = np.abs(raw_arr - np.round(raw_arr, 2)) < 1e-9
                        existing_cents = np.zeros_like(raw_arr)
                        for m_exact in pre_existing.values():
                            existing_sum = existing_sum + m_exact
                            existing_err = existing_err + np.spacing(
                                np.abs(m_exact).astype(np.float32)
                            ).astype(np.float64)
                            all_exact_cents = all_exact_cents & (
                                np.abs(m_exact - np.round(m_exact, 2)) < 1e-9
                            )
                            existing_cents = existing_cents + np.round(m_exact * 100.0)
                        rem_cents = np.round(raw_arr * 100.0) - existing_cents
                        per_month_cent = (rem_cents / k) / 100.0
                        per_month_f64 = (raw_arr - existing_sum) / k
                        per_month = where(
                            all_exact_cents, per_month_cent, per_month_f64
                        )
                        annual_ulp = np.spacing(
                            np.abs(raw_arr).astype(np.float32)
                        ).astype(np.float64)
                        month_ulp = np.spacing(
                            np.abs(per_month).astype(np.float32)
                        ).astype(np.float64)
                        err_bound = (
                            2.0 * (annual_ulp + existing_err) / k
                            + 4.0 * month_ulp
                            + 1e-4
                        )
                        for m in unfilled:
                            sidecar[(bn, str(m))] = (per_month, err_bound)
                self._al_tanf_exact_f64 = sidecar
            except Exception:
                pass

        return result

    set_input_with_al_tanf_precision._al_tanf_precision_wrapped = True
    Holder.set_input = set_input_with_al_tanf_precision


_install_al_tanf_precision_hook()


def _lookup_exact_monthly_f64(entity, variable_name, period, observed):
    """Return recorded float64 monthly input element-wise when consistent with storage."""
    sim = entity.simulation
    holder = sim.get_holder(variable_name)
    sidecar = getattr(holder, "_al_tanf_exact_f64", None)
    fallback = _recover_monthly_f64(observed)
    if not sidecar:
        return fallback

    p_str = str(period)
    raw_f64 = observed.astype(np.float64)
    for bn in sim._get_visible_branch_names():
        if not _branch_has_own_input(holder, period, bn):
            continue
        entry = sidecar.get((bn, p_str))
        if entry is None:
            return fallback
        exact, err_bound = entry
        if exact.shape != observed.shape:
            return fallback
        valid = np.abs(exact - raw_f64) <= err_bound
        return where(valid, exact, fallback)
    return fallback


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income or expense in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.entity.key != entity.entity.key:
        return entity(variable_name, period).astype(np.float64)
    if var.definition_period == YEAR:
        annual = _recover_annual_f64(entity(variable_name, period.this_year))
        if var.quantity_type == STOCK:
            return annual
        return annual / MONTHS_IN_YEAR
    if var.definition_period == MONTH:
        return _recover_monthly_f64(entity(variable_name, period))
    return entity(variable_name, period).astype(np.float64)


class _Float64PersonProxy:
    """Read-only proxy supplying exact float64 monthly source values to custom reforms."""

    def __init__(self, person):
        self._person = person

    def __call__(self, variable_name, period, options=None, *args, **kwargs):
        if options is not None or args or kwargs:
            return self._person(variable_name, period, options, *args, **kwargs)
        var = self._person.simulation.tax_benefit_system.variables.get(variable_name)
        if var is not None and var.value_type is float:
            p = to_period(period)
            if p.unit == MONTH and p.size == 1:
                if var.definition_period == YEAR:
                    annual = _recover_annual_f64(
                        self._person(variable_name, p.this_year)
                    )
                    if var.quantity_type == STOCK:
                        return annual
                    return annual / MONTHS_IN_YEAR
                if variable_name == "tanf_gross_earned_income":
                    return self._person(variable_name, period).astype(np.float64)
                return _recover_monthly_f64(self._person(variable_name, period))
            if p.unit == YEAR and p.size == 1 and var.definition_period == YEAR:
                return _recover_annual_f64(self._person(variable_name, period))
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


def _reformed_person_gross_f64(person, period, parameters, monthly_gross):
    """Preserve source precision under custom tanf_gross_earned_income reforms."""
    system = person.simulation.tax_benefit_system
    var = system.variables["tanf_gross_earned_income"]
    if var.is_neutralized:
        return np.zeros(person.count, dtype=np.float64)
    try:
        if bool(parameters(period).gov.abolitions.tanf_gross_earned_income):
            return np.zeros(person.count, dtype=np.float64)
    except Exception:
        pass

    fallback = _recover_monthly_f64(monthly_gross)

    # Pure adds-only replacement variable (list/tuple or parameter-path string):
    adds_list = None
    if isinstance(var.adds, (list, tuple)):
        adds_list = list(var.adds)
    elif isinstance(var.adds, str):
        try:
            resolved = parameters(period)
            for part in var.adds.split("."):
                resolved = resolved[part]
            if isinstance(resolved, (list, tuple)):
                adds_list = list(resolved)
        except Exception:
            adds_list = None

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
        tol = 2.0 * np.spacing(np.abs(monthly_gross)).astype(np.float64) + 1e-4
        valid = np.abs(total_f64 - monthly_gross.astype(np.float64)) <= tol
        return where(valid, total_f64, fallback)

    # Formula-based replacement (2-arg or 3-arg, including formulas using add()):
    formula = var.get_formula(period)
    if formula is not None:
        try:
            proxy = _Float64PersonProxy(person)
            raw_eval = np.asarray(
                _call_reform_formula(formula, proxy, period, parameters),
                dtype=np.float64,
            )
            if raw_eval.ndim == 0:
                raw_eval = np.full(person.count, float(raw_eval), dtype=np.float64)
            if raw_eval.shape == monthly_gross.shape:
                if var.defined_for is not None:
                    raw_eval = where(monthly_gross == 0, 0.0, raw_eval)
                tol = 2.0 * np.spacing(np.abs(monthly_gross)).astype(np.float64) + 1e-4
                valid = np.abs(raw_eval - monthly_gross.astype(np.float64)) <= tol
                return where(valid, raw_eval, fallback)
        except Exception:
            pass

    return fallback


def _compute_al_tanf_countable_earned_f64(spm_unit, period, parameters):
    """Compute Alabama TANF countable earned income in float64."""
    p = parameters(period).gov.states.al.dhs.tanf.income
    person = spm_unit.members
    # Read tanf_gross_earned_income unconditionally so Core tracks the
    # dependency for branch invalidation when a branch overrides it.
    monthly_gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
        person_gross_clean = _lookup_exact_monthly_f64(
            person, "tanf_gross_earned_income", period, monthly_gross
        )
    elif reform_changed_variable(
        person.simulation.tax_benefit_system,
        "tanf_gross_earned_income",
        period,
    ):
        person_gross_clean = _reformed_person_gross_f64(
            person, period, parameters, monthly_gross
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
    return max_(
        gross_earned - work_expense - childcare_expenses - adult_care_expenses,
        0.0,
    )


def _compute_tanf_unearned_f64(spm_unit, period, parameters):
    """Compute SPM-unit TANF gross unearned income in float64, recovering per person."""
    person = spm_unit.members
    sim = person.simulation
    person_unearned_obs = person("tanf_gross_unearned_income", period)
    if has_input_for_period(sim, "tanf_gross_unearned_income", period):
        person_unearned = _lookup_exact_monthly_f64(
            person, "tanf_gross_unearned_income", period, person_unearned_obs
        )
        return spm_unit.sum(person_unearned)
    if reform_changed_variable(
        sim.tax_benefit_system, "tanf_gross_unearned_income", period
    ):
        return spm_unit.sum(_recover_monthly_f64(person_unearned_obs))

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
    return where(valid, unit_unearned, fallback)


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
