from functools import wraps

from policyengine_core.holders import Holder
from policyengine_core.periods import MONTH, YEAR
from policyengine_core.periods import period as to_period

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _recover_annual_f64(values):
    """Recover exact float64 annual cents only when round-trip matches float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == values, annual_cents, raw_f64)


def _recover_monthly_f64(values):
    """Recover exact float64 monthly cents or annual-cent/12 shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        as_f32 = raw_f64.astype(np.float32)
        if not np.array_equal(as_f32.astype(np.float64), raw_f64):
            return raw_f64
        values = as_f32
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    a12 = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    annual_prorated = a12 / MONTHS_IN_YEAR
    is_annual_cent = (annual_prorated.astype(np.float32) == values) | (
        (a12.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == values
    )
    return where(
        is_monthly_cent,
        monthly_cents,
        where(is_annual_cent, annual_prorated, raw_f64),
    )


def _branch_has_own_input(holder, sub_period, eff_branch):
    """Whether ``eff_branch`` itself (excluding ancestors) stores an input for ``sub_period``."""
    sim = getattr(holder, "simulation", None)
    if sim is not None:
        user_keys = getattr(sim, "_user_input_keys", None)
        if user_keys is not None:
            return (holder.variable.name, eff_branch, sub_period) in user_keys
    if hasattr(holder, "_stores_user_input"):
        try:
            return bool(holder._stores_user_input(sub_period, eff_branch))
        except Exception:
            pass
    return False


def _install_tanf_gross_earned_precision_hook():
    """Record float64 monthly shares when tanf_gross_earned_income inputs are set.

    Leaves ``tanf_gross_earned_income.set_input`` as Core's native
    ``set_input_divide_by_period`` so Core's identity check stays intact across
    all states, while preserving pre-float32 annual and partial-year precision
    for Alabama's 30% work-expense deduction.
    """
    orig_set_input = Holder.set_input
    if getattr(orig_set_input, "_al_tanf_precision_wrapped", False):
        return

    @wraps(orig_set_input)
    def set_input_with_al_tanf_precision(self, period, array, branch_name="default"):
        if self.variable.name != "tanf_gross_earned_income":
            return orig_set_input(self, period, array, branch_name)

        p = to_period(period)
        sim = getattr(self, "simulation", None)
        eff_branch = (
            branch_name
            if branch_name != "default"
            else getattr(sim, "branch_name", "default")
        )
        # Mirror Core's set_input_divide_by_period: inspect ONLY inputs stored
        # directly on eff_branch (never ancestor branches).
        existing_f64 = {}
        existing_err = {}
        months_in_year = None
        if p.unit == YEAR and p.size == 1:
            months_in_year = p.get_subperiods(MONTH)
            prev_sidecar = getattr(self, "_al_tanf_exact_f64", None) or {}
            for m in months_in_year:
                if _branch_has_own_input(self, m, eff_branch):
                    ms = str(m)
                    entry = prev_sidecar.get((eff_branch, ms))
                    if entry is not None:
                        val_m = entry[0]
                    else:
                        arr_m = self.get_array(m, eff_branch)
                        val_m = (
                            _recover_monthly_f64(arr_m) if arr_m is not None else None
                        )
                    if val_m is not None:
                        existing_f64[ms] = val_m
                        existing_err[ms] = np.spacing(
                            np.abs(val_m).astype(np.float32)
                        ).astype(np.float64)

        result = orig_set_input(self, period, array, branch_name)

        try:
            raw = np.asarray(array)
            count = self.population.count
            if raw.ndim == 0:
                arr64 = np.full(count, float(raw), dtype=np.float64)
            elif raw.dtype == np.float32:
                arr64 = _recover_annual_f64(raw)
            else:
                arr64 = raw.astype(np.float64, copy=True)

            # Copy-on-write so Holder.clone() never shares mutable sidecar state.
            sidecar = dict(getattr(self, "_al_tanf_exact_f64", None) or {})
            if p.unit == MONTH and p.size == 1:
                err = (
                    2.0
                    * np.spacing(np.abs(arr64).astype(np.float32)).astype(np.float64)
                    + 1e-4
                )
                sidecar[(eff_branch, str(p))] = (arr64, err)
            elif months_in_year is not None:
                remaining = arr64.copy()
                other_err = np.zeros(count, dtype=np.float64)
                to_fill = []
                for m in months_in_year:
                    ms = str(m)
                    if ms in existing_f64:
                        remaining = remaining - existing_f64[ms]
                        other_err = other_err + existing_err[ms]
                    else:
                        to_fill.append(ms)
                if to_fill:
                    k = len(to_fill)
                    share = remaining / k
                    # Bound accumulated float32 subtraction + division error
                    # per person so multi-month partial-year inputs validate cleanly.
                    ann_err = np.spacing(np.abs(arr64).astype(np.float32)).astype(
                        np.float64
                    )
                    share_err = np.spacing(np.abs(share).astype(np.float32)).astype(
                        np.float64
                    )
                    err = 2.0 * (ann_err + other_err) / k + 2.0 * share_err + 1e-4
                    for ms in to_fill:
                        sidecar[(eff_branch, ms)] = (share, err)
            self._al_tanf_exact_f64 = sidecar
        except Exception:
            pass
        return result

    set_input_with_al_tanf_precision._al_tanf_precision_wrapped = True
    Holder.set_input = set_input_with_al_tanf_precision


_install_tanf_gross_earned_precision_hook()


def _lookup_exact_tanf_gross_f64(person, period, monthly_gross):
    """Return recorded float64 monthly input per person when consistent with storage."""
    sim = person.simulation
    holder = sim.get_holder("tanf_gross_earned_income")
    sidecar = getattr(holder, "_al_tanf_exact_f64", None)
    fallback = _recover_monthly_f64(monthly_gross)
    if not sidecar:
        return fallback

    p_str = str(period)
    raw_f64 = monthly_gross.astype(np.float64)
    # Walk visible branches from child to ancestor; stop at the first branch
    # that actually owns an input for this period (matching Core inheritance).
    for bn in sim._get_visible_branch_names():
        if not _branch_has_own_input(holder, period, bn):
            continue
        entry = sidecar.get((bn, p_str))
        if entry is None:
            return fallback
        exact, err_bound = entry
        if exact.shape != monthly_gross.shape:
            return fallback
        # Validate element-wise per person so one household never affects another.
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

    def __call__(self, variable_name, period, *args, **kwargs):
        if args or kwargs:
            return self._person(variable_name, period, *args, **kwargs)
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

    # Pure adds-only replacement variable (list/tuple or parameter-path string,
    # with no custom formula/subtracts/guards):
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

    # Formula-based replacement: re-evaluate the reform's own formula using
    # float64 source values so intentional rounding (e.g. np.round(..., 2))
    # stays intact while plain source sums keep exact float64 precision.
    formula = var.get_formula(period)
    if formula is not None:
        try:
            proxy = _Float64PersonProxy(person)
            raw_eval = np.asarray(formula(proxy, period, parameters), dtype=np.float64)
            if raw_eval.ndim == 0:
                raw_eval = np.full(person.count, float(raw_eval), dtype=np.float64)
            if raw_eval.shape == monthly_gross.shape:
                if var.defined_for is not None:
                    # Preserve defined_for zeroing from observed monthly_gross.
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
        person_gross_clean = _lookup_exact_tanf_gross_f64(person, period, monthly_gross)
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
    """Compute SPM-unit TANF gross unearned income in float64."""
    person = spm_unit.members
    sim = person.simulation
    observed = add(spm_unit, period, ["tanf_gross_unearned_income"])
    fallback = _recover_monthly_f64(observed)
    if has_input_for_period(sim, "tanf_gross_unearned_income", period):
        return fallback
    if reform_changed_variable(
        sim.tax_benefit_system, "tanf_gross_unearned_income", period
    ):
        return fallback
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    person_unearned = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        if source in sim.tax_benefit_system.variables:
            person_unearned = person_unearned + _monthly_exact_f64(
                person, source, period
            )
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
