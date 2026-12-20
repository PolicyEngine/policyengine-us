from functools import wraps

from policyengine_core.holders import Holder
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.periods import period as to_period

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)

# Unique-cent float32 threshold (2^17 = $131,072): above this magnitude float32
# ULP exceeds $0.01, so component expansion is guarded per row.
_UNIQUE_CENT_LIMIT = 131_072.0


def _recover_annual_f64(values):
    """Recover exact float64 annual cents only when round-trip matches float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    annual_cents = np.round(raw_f64, 2)
    return where(annual_cents.astype(np.float32) == values, annual_cents, raw_f64)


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


def _install_id_tafi_monthly_precision_hook():
    """Record exact float64/cent monthly inputs on Holder.set_input for MONTH float vars.

    Preserves exact partial-year allocations, exact explicit subminimum monthly
    inputs (never promoting $9.9999 to $10), and exact cent division without
    mutating shared Holder.clone() state or stripping existing hook markers.
    """
    orig_set_input = Holder.set_input
    if getattr(orig_set_input, "_id_tafi_precision_wrapped", False):
        return

    @wraps(orig_set_input)
    def set_input_with_id_tafi_precision(self, period, array, *args, **kwargs):
        var = getattr(self, "variable", None)
        is_target = (
            var is not None
            and var.definition_period == MONTH
            and var.value_type is float
        )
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
                            self.population.count, float(raw_arr), dtype=np.float64
                        )
                    else:
                        raw_arr = raw_arr.copy()
                    if p_obj.unit == YEAR:
                        # Only inspect months already owned by the destination
                        # branch (matching Core's set_input_divide_by_period).
                        pre_existing = {}
                        sidecar_cur = getattr(self, "_id_tafi_exact_f64", None) or {}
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
                # Copy-on-write so Holder.clone() never shares mutable sidecar state.
                old_sidecar = getattr(self, "_id_tafi_exact_f64", None)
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
                        # Exact integer-cent subtraction eliminates float64
                        # binary residue such as ($365.96 - $255.96)/11 = 9.999999999999998.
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
                self._id_tafi_exact_f64 = sidecar
            except Exception:
                pass

        return result

    set_input_with_id_tafi_precision._id_tafi_precision_wrapped = True
    Holder.set_input = set_input_with_id_tafi_precision


_install_id_tafi_monthly_precision_hook()


def _recover_monthly_f64(values, entity=None, variable_name=None, period=None):
    """Recover exact float64 monthly value from sidecar (when input) or float32 round-trip."""
    raw_f64 = values.astype(np.float64)

    # Check exact sidecar first whenever this monthly variable has an input
    # visible on the current branch chain.
    if entity is not None and variable_name is not None and period is not None:
        sim = entity.simulation
        var = sim.tax_benefit_system.variables.get(variable_name)
        if (
            var is not None
            and var.definition_period == MONTH
            and has_input_for_period(sim, variable_name, period)
        ):
            holder = sim.get_holder(variable_name)
            sidecar = getattr(holder, "_id_tafi_exact_f64", None)
            if sidecar:
                p_str = str(period)
                for bn in sim._get_visible_branch_names():
                    if not _branch_has_own_input(holder, period, bn):
                        continue
                    entry = sidecar.get((bn, p_str))
                    if entry is not None:
                        exact, err_bound = entry
                        if exact.shape == values.shape:
                            valid = np.abs(exact - raw_f64) <= err_bound
                            # Fall back per-element to safe round-trip recovery
                            fallback = _recover_monthly_roundtrip_f64(values)
                            return where(valid, exact, fallback)
                    break

    return _recover_monthly_roundtrip_f64(values)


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


def _eval_annual_source_f64(entity, source, year, _depth=0):
    """Evaluate a YEAR source in float64, expanding pure adds aggregates (including cross-entity)."""
    raw = entity(source, year)
    sim = entity.simulation
    system = sim.tax_benefit_system
    var = system.variables[source]
    recovered_raw = _recover_annual_f64(raw)
    if (
        _depth >= 3
        or not isinstance(var.adds, (list, tuple))
        or len(var.adds) == 0
        or bool(getattr(var, "subtracts", None))
        or var.defined_for is not None
        or var.calculate_output is not None
        or var.end is not None
        or getattr(var, "formulas", None)
        or has_input_for_period(sim, source, year)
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
    within_cent_range = np.ones(entity.count, dtype=bool)
    for sub in var.adds:
        sub_var = system.variables[sub]
        if sub_var.entity.key == entity.entity.key:
            sv = _eval_annual_source_f64(entity, sub, year, _depth + 1)
            within_cent_range = within_cent_range & (np.abs(sv) < _UNIQUE_CENT_LIMIT)
            total = total + sv
        else:
            # Group aggregate summing a person-level YEAR variable (e.g. tax_unit_social_security).
            person_pop = sim.populations[person_key]
            pv = _eval_annual_source_f64(person_pop, sub, year, _depth + 1)
            within_cent_range = within_cent_range & entity.all(
                np.abs(pv) < _UNIQUE_CENT_LIMIT
            )
            total = total + entity.sum(pv)
    return where(within_cent_range, total, recovered_raw)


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
    monthly_total = np.zeros(spm_unit.count, dtype=np.float64)

    def _apply_mask_and_sum(person_arr):
        if exempt_mask is not None:
            person_arr = where(exempt_mask, 0.0, person_arr)
        return spm_unit.sum(person_arr)

    for source in sources:
        if source not in system.variables:
            # Core supports arbitrary parameter paths (including indexed brackets)
            # inside `adds` lists, evaluated per person on Person-entity aggregates.
            param_val = _resolve_param_path(system.parameters, source, period)
            person_arr = np.full(person.count, param_val, dtype=np.float64)
            monthly_total = monthly_total + _apply_mask_and_sum(person_arr)
            continue

        var = system.variables[source]
        def_period = var.definition_period
        is_year = def_period == YEAR
        is_month = def_period == MONTH
        is_stock = var.quantity_type == STOCK

        if var.entity.key == person.entity.key:
            if is_year:
                person_arr = _eval_annual_source_f64(person, source, year)
            elif is_month:
                person_arr = _recover_monthly_f64(
                    person(source, period), person, source, period
                )
            else:
                # ETERNITY or other non-YEAR/MONTH period: avoid has_input_for_period(MONTH).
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
            else:
                person_arr = group_proj(source, period).astype(np.float64)

        unit_sum = _apply_mask_and_sum(person_arr)
        if is_year and not is_stock:
            annual_flow_total = annual_flow_total + unit_sum
        else:
            monthly_total = monthly_total + unit_sum

    return annual_flow_total / MONTHS_IN_YEAR + monthly_total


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
        | is_divorced
    )
    is_potential_dependent = age_eligible_child & ~is_ever_married
    # IDAPA 16.03.08.215.03 contains no separate-tax-filing exception; use
    # assistance-unit headship and known parent/caretaker relationships rather
    # than tax-unit filing roles. Respect known household caretakers and parent
    # links (IDAPA 16.03.08.126.02 child-only grants) before inferring minor
    # headship from relative age alone.
    is_hh_head = person("is_household_head", year)
    is_known_parent = person("is_parent", year)
    hh_has_adult_or_head = person.household.any(~is_potential_dependent | is_hh_head)
    unit_has_parent_links = spm_unit.project(spm_unit.any(has_parent_ids(person, year)))
    needs_inferred_head = ~hh_has_adult_or_head & ~unit_has_parent_links
    age = person("age_in_month", period)
    oldest = age == spm_unit.project(spm_unit.max(age))
    has_younger_member = age > spm_unit.project(spm_unit.min(age))
    heads_unit = (
        is_hh_head
        | is_known_parent
        | (needs_inferred_head & oldest & has_younger_member)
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
    return where(np.abs(countable) < 1e-12, 0.0, countable)


class id_tafi_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable earned income"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 010.06/.07, 125, 126.02, 127, 215.03 (7-1-98), 252 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=16",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=17",
        "https://adminrules.idaho.gov/rules/2018%20Archive/16/160308.pdf#page=6",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        return _countable_earned_income_f64(spm_unit, period, parameters)
