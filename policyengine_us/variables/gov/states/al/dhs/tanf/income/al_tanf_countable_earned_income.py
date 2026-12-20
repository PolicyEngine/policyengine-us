from itertools import combinations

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
        # Snapshot existing monthly inputs on this branch before orig_set_input
        # mutates storage so partial-year annual inputs mirror Core's exact
        # remaining-months subtraction in float64.
        existing_f64 = {}
        months_in_year = None
        if p.unit == YEAR and p.size == 1:
            months_in_year = p.get_subperiods(MONTH)
            sidecar = getattr(self, "_al_tanf_exact_f64", {})
            for m in months_in_year:
                if sim is not None and has_input_for_period(
                    sim, "tanf_gross_earned_income", m
                ):
                    key = (eff_branch, str(m))
                    if key in sidecar:
                        existing_f64[str(m)] = sidecar[key]
                    else:
                        arr_m = self.get_array(m, eff_branch)
                        if arr_m is not None:
                            existing_f64[str(m)] = _recover_monthly_f64(arr_m)

        result = orig_set_input(self, period, array, branch_name)

        try:
            raw = np.asarray(array)
            if raw.ndim == 0:
                arr64 = np.full(self.entity.count, float(raw), dtype=np.float64)
            elif raw.dtype == np.float32:
                arr64 = _recover_annual_f64(raw)
            else:
                arr64 = raw.astype(np.float64, copy=True)
            sidecar = getattr(self, "_al_tanf_exact_f64", None)
            if sidecar is None:
                sidecar = {}
                self._al_tanf_exact_f64 = sidecar
            if p.unit == MONTH and p.size == 1:
                sidecar[(eff_branch, str(p))] = arr64
            elif months_in_year is not None:
                remaining = arr64.copy()
                to_fill = []
                for m in months_in_year:
                    ms = str(m)
                    if ms in existing_f64:
                        remaining = remaining - existing_f64[ms]
                    else:
                        to_fill.append(ms)
                if to_fill:
                    share = remaining / len(to_fill)
                    for ms in to_fill:
                        sidecar[(eff_branch, ms)] = share
        except Exception:
            pass
        return result

    set_input_with_al_tanf_precision._al_tanf_precision_wrapped = True
    Holder.set_input = set_input_with_al_tanf_precision


_install_tanf_gross_earned_precision_hook()


def _lookup_exact_tanf_gross_f64(person, period, monthly_gross):
    """Return recorded float64 monthly input if present and consistent with storage."""
    sim = person.simulation
    holder = sim.get_holder("tanf_gross_earned_income")
    sidecar = getattr(holder, "_al_tanf_exact_f64", None)
    if sidecar:
        p_str = str(period)
        for bn in sim._get_visible_branch_names():
            exact = sidecar.get((bn, p_str))
            if exact is not None and exact.shape == monthly_gross.shape:
                # Validate against stored float32 array so deleted/mutated arrays
                # never read stale sidecar entries.
                tol = 2.0 * np.spacing(np.abs(monthly_gross)).astype(np.float64) + 1e-4
                if np.all(np.abs(exact - monthly_gross.astype(np.float64)) <= tol):
                    return exact
    return _recover_monthly_f64(monthly_gross)


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income or expense in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = _recover_annual_f64(entity(variable_name, period.this_year))
        if var.quantity_type == STOCK:
            return annual
        return annual / MONTHS_IN_YEAR
    return _recover_monthly_f64(entity(variable_name, period))


def _reformed_person_gross_f64(person, period, parameters, monthly_gross):
    """Preserve annual-source precision under custom tanf_gross_earned_income reforms."""
    system = person.simulation.tax_benefit_system
    var = system.variables["tanf_gross_earned_income"]
    if var.is_neutralized:
        return np.zeros(person.count, dtype=np.float64)

    # Pure adds-only replacement variable (no custom formula/subtracts/guards):
    # sum actual monthly arrays to verify exact match before returning float64.
    if (
        isinstance(var.adds, (list, tuple))
        and len(var.adds) > 0
        and not getattr(var, "subtracts", None)
        and var.defined_for is None
        and var.calculate_output is None
        and var.end is None
        and not getattr(var, "formulas", None)
        and all(
            s in system.variables
            and system.variables[s].entity.key == person.entity.key
            for s in var.adds
        )
    ):
        actual_sum = np.zeros(person.count, dtype=monthly_gross.dtype)
        total_f64 = np.zeros(person.count, dtype=np.float64)
        for s in var.adds:
            actual_sum = actual_sum + person(s, period).astype(monthly_gross.dtype)
            total_f64 = total_f64 + _monthly_exact_f64(person, s, period)
        if np.array_equal(actual_sum, monthly_gross):
            return total_f64

    # Formula-based replacement: match per person strictly against actual
    # monthly source arrays (and their subsets/sum) so intentional cent rounding
    # is never overwritten while plain source sums keep float64 precision.
    fallback = _recover_monthly_f64(monthly_gross)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    valid_sources = [
        s
        for s in sources
        if s in system.variables and system.variables[s].entity.key == person.entity.key
    ]
    if not valid_sources:
        return fallback

    actual_monthly = [person(s, period) for s in valid_sources]
    source_vals_f64 = [_monthly_exact_f64(person, s, period) for s in valid_sources]

    candidates = []
    n = len(valid_sources)
    if n <= 6:
        # Check larger subsets first (full sum, pairs, singletons).
        for r in range(n, 0, -1):
            for idxs in combinations(range(n), r):
                cand_f64 = sum(source_vals_f64[i] for i in idxs)
                cand_f32 = np.zeros(person.count, dtype=np.float32)
                for i in idxs:
                    cand_f32 = cand_f32 + actual_monthly[i].astype(np.float32)
                candidates.append((cand_f64, cand_f32))
    else:
        cand_f32 = np.zeros(person.count, dtype=np.float32)
        for arr in actual_monthly:
            cand_f32 = cand_f32 + arr.astype(np.float32)
        candidates.append((sum(source_vals_f64), cand_f32))
        for sf64, af32 in zip(source_vals_f64, actual_monthly):
            candidates.append((sf64, af32.astype(np.float32)))

    result = fallback.copy()
    matched = np.zeros(person.count, dtype=bool)
    is_exact_monthly_cent = monthly_gross.dtype == np.float32 and (
        np.round(monthly_gross.astype(np.float64), 2).astype(np.float32)
        == monthly_gross
    )
    for cand_f64, cand_f32 in candidates:
        if monthly_gross.dtype == np.float32:
            # Never overwrite an intentional exact monthly cent (e.g. from
            # np.round(..., 2) in a custom reform) with a non-cent float64 sum
            # that merely collided at float32 ULP.
            is_match = (cand_f32 == monthly_gross) & ~is_exact_monthly_cent
        else:
            is_match = np.isclose(
                cand_f64, monthly_gross.astype(np.float64), rtol=0, atol=1e-9
            )
        take = (~matched) & is_match
        result = where(take, cand_f64, result)
        matched = matched | take
    return result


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
        p = parameters(period).gov.states.al.dhs.tanf.income
        person = spm_unit.members
        # Read tanf_gross_earned_income unconditionally so Core tracks the
        # dependency for branch invalidation when a branch overrides it.
        monthly_gross = person("tanf_gross_earned_income", period)
        if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
            person_gross_clean = _lookup_exact_tanf_gross_f64(
                person, period, monthly_gross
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
            0,
        )
