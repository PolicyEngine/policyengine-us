from contextvars import ContextVar
from copy import deepcopy
from functools import wraps
import inspect
import numbers

import numpy as np
from policyengine_core import periods as pe_periods
from policyengine_core.holders import Holder
from policyengine_core.simulations.simulation_builder import SimulationBuilder

_IN_BUILDER_LOAD = ContextVar("ltss_mn_in_builder_load", default=False)
_IN_INVALIDATION = ContextVar("ltss_mn_in_invalidation", default=False)

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "ut_medicaid_ltss_private_pay_rate": (
        "ut_medicaid_ltss_private_pay_rate_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income_override": (
        "medicaid_ltss_gross_unearned_income_override_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income_override": (
        "medicaid_ltss_gross_earned_income_override_precision_residual"
    ),
    "medicaid_ltss_cost_of_care": "medicaid_ltss_cost_of_care_precision_residual",
    "ma_medicaid_ltss_six_month_deductible_bills": (
        "ma_medicaid_ltss_six_month_deductible_bills_precision_residual"
    ),
    "medicaid_ltss_medically_needy_expenses": (
        "medicaid_ltss_medically_needy_expenses_precision_residual"
    ),
    "medicaid_ltss_excluded_non_income": (
        "medicaid_ltss_excluded_non_income_precision_residual"
    ),
    "medicaid_ltss_state_local_needs_based_assistance": (
        "medicaid_ltss_state_local_needs_based_assistance_precision_residual"
    ),
    "medicaid_ltss_countable_income": (
        "medicaid_ltss_countable_income_precision_residual"
    ),
    "medicaid_ltss_countable_income_override": (
        "medicaid_ltss_countable_income_override_precision_residual"
    ),
    "medicaid_ltss_individual_countable_income": (
        "medicaid_ltss_individual_countable_income_precision_residual"
    ),
    "medicaid_ltss_individual_countable_income_override": (
        "medicaid_ltss_individual_countable_income_precision_residual"
    ),
    "medicaid_ltss_countable_resources": (
        "medicaid_ltss_countable_resources_precision_residual"
    ),
    "medicaid_ltss_individual_countable_resources": (
        "medicaid_ltss_individual_countable_resources_precision_residual"
    ),
    "medicaid_ltss_community_spouse_countable_resources": (
        "medicaid_ltss_community_spouse_countable_resources_precision_residual"
    ),
    "medicaid_ltss_non_delaware_community_spouse_countable_resources": (
        "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual"
    ),
    "medicaid_ltss_csra_resources_awaiting_transfer": (
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual"
    ),
    "medicaid_ltss_csra": "medicaid_ltss_csra_precision_residual",
    "medicaid_ltss_csra_override": "medicaid_ltss_csra_precision_residual",
    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
    ),
    "medicaid_ltss_mmmna": "medicaid_ltss_mmmna_precision_residual",
    "medicaid_ltss_mmmna_override": ("medicaid_ltss_mmmna_override_precision_residual"),
    "la_medicaid_ltss_prior_csra_award": (
        "la_medicaid_ltss_prior_csra_award_precision_residual"
    ),
    "md_medicaid_ltss_d2f_medical_expenses": (
        "md_medicaid_ltss_d2f_medical_expenses_precision_residual"
    ),
    "nc_medicaid_ltss_unmet_medical_needs": (
        "nc_medicaid_ltss_unmet_medical_needs_precision_residual"
    ),
    "medicaid_ltss_qit_adjusted_earned_income": (
        "medicaid_ltss_qit_adjusted_earned_income_precision_residual"
    ),
    "medicaid_ltss_qit_adjusted_unearned_income": (
        "medicaid_ltss_qit_adjusted_unearned_income_precision_residual"
    ),
    "va_medicaid_ltss_home_tax_assessed_value": (
        "va_medicaid_ltss_home_tax_assessed_value_precision_residual"
    ),
    "wi_medicaid_ltss_notified_deductible_amount": (
        "wi_medicaid_ltss_notified_deductible_amount_precision_residual"
    ),
    "wi_medicaid_ltss_notified_monthly_countable_income": (
        "wi_medicaid_ltss_notified_monthly_countable_income_precision_residual"
    ),
    "medicaid_ltss_irwe_monthly_payments": (
        "medicaid_ltss_irwe_monthly_payments_precision_residual"
    ),
    "medicaid_ltss_irwe_monthly_reimbursements": (
        "medicaid_ltss_irwe_monthly_reimbursements_precision_residual"
    ),
    "medicaid_ltss_irwe_monthly_business_expenses": (
        "medicaid_ltss_irwe_monthly_business_expenses_precision_residual"
    ),
    "medicaid_ltss_irwe_nonrecurring_payment": (
        "medicaid_ltss_irwe_nonrecurring_payment_precision_residual"
    ),
    "medicaid_ltss_irwe_nonrecurring_reimbursement": (
        "medicaid_ltss_irwe_nonrecurring_reimbursement_precision_residual"
    ),
    "medicaid_ltss_irwe_nonrecurring_business_expenses": (
        "medicaid_ltss_irwe_nonrecurring_business_expenses_precision_residual"
    ),
}

COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
COUNTABLE_INCOME_MARKER_VAR = "medicaid_ltss_countable_income_explicit_marker"
INDIVIDUAL_COUNTABLE_INCOME_VAR = "medicaid_ltss_individual_countable_income"
INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR = (
    "medicaid_ltss_individual_countable_income_override"
)
INDIVIDUAL_COUNTABLE_INCOME_MARKER_VAR = (
    "medicaid_ltss_individual_countable_income_explicit_marker"
)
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
ABD_VAR = "is_ssi_aged_blind_disabled"
ABD_MARKER_VAR = "medicaid_ltss_abd_explicit_marker"
MC_ELIG_VAR = "is_medicare_eligible"
MC_ELIG_MARKER_VAR = "medicaid_ltss_is_medicare_eligible_explicit_marker"
MC_ENR_VAR = "medicare_enrolled"
MC_ENR_MARKER_VAR = "medicaid_ltss_medicare_enrolled_explicit_marker"
SSI_SGA_VAR = "ssi_engaged_in_sga"
SSI_SGA_MARKER_VAR = "medicaid_ltss_ssi_engaged_in_sga_explicit_marker"
SSI_DIS_VAR = "is_ssi_disabled"
SSI_DIS_MARKER_VAR = "medicaid_ltss_is_ssi_disabled_explicit_marker"
GROSS_U_VAR = "medicaid_ltss_gross_unearned_income"
GROSS_U_OVERRIDE_VAR = "medicaid_ltss_gross_unearned_income_override"
GROSS_U_MARKER_VAR = "medicaid_ltss_gross_unearned_income_explicit_marker"
GROSS_E_VAR = "medicaid_ltss_gross_earned_income"
GROSS_E_OVERRIDE_VAR = "medicaid_ltss_gross_earned_income_override"
GROSS_E_MARKER_VAR = "medicaid_ltss_gross_earned_income_explicit_marker"
SS_VAR = "social_security"
SS_COMPONENT_VARS = (
    "social_security_retirement",
    "social_security_disability",
    "social_security_dependents",
    "social_security_survivors",
    "social_security_retirement_reported",
    "social_security_disability_reported",
    "social_security_dependents_reported",
    "social_security_survivors_reported",
)
SS_MARKER_VAR = "medicaid_ltss_social_security_explicit_marker"
CR_VAR = "medicaid_ltss_countable_resources"
CR_MARKER_VAR = "medicaid_ltss_countable_resources_explicit_marker"
CS_CR_VAR = "medicaid_ltss_community_spouse_countable_resources"
CS_CR_MARKER_VAR = "medicaid_ltss_community_spouse_countable_resources_explicit_marker"
CSRA_VAR = "medicaid_ltss_csra"
CSRA_OVERRIDE_VAR = "medicaid_ltss_csra_override"
CSRA_MARKER_VAR = "medicaid_ltss_csra_explicit_marker"
MMMNA_VAR = "medicaid_ltss_mmmna"
MMMNA_OVERRIDE_VAR = "medicaid_ltss_mmmna_override"
MMMNA_MARKER_VAR = "medicaid_ltss_mmmna_explicit_marker"
STATE_LOCAL_AID_VAR = "medicaid_ltss_state_local_needs_based_assistance"
STATE_LOCAL_AID_MARKER_VAR = (
    "medicaid_ltss_state_local_needs_based_assistance_explicit_marker"
)
INITIAL_DETERMINATION_VAR = "medicaid_ltss_is_initial_eligibility_determination"
INITIAL_DETERMINATION_MARKER_VAR = (
    "medicaid_ltss_is_initial_eligibility_determination_explicit_marker"
)

SPARSE_OVERRIDE_MAP = {
    COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_OVERRIDE_VAR,
    INDIVIDUAL_COUNTABLE_INCOME_VAR: INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
    GROSS_U_VAR: GROSS_U_OVERRIDE_VAR,
    GROSS_E_VAR: GROSS_E_OVERRIDE_VAR,
    CSRA_VAR: CSRA_OVERRIDE_VAR,
    MMMNA_VAR: MMMNA_OVERRIDE_VAR,
}

_YEAR_MARKER_VARS = frozenset(
    {
        AGE_VAR,
        ABD_VAR,
        MC_ELIG_VAR,
        MC_ENR_VAR,
        SSI_SGA_VAR,
        SSI_DIS_VAR,
        SS_VAR,
        *SS_COMPONENT_VARS,
    }
)
_ALL_MARKER_MAP = {
    COST_OF_CARE_VAR: COST_OF_CARE_MARKER_VAR,
    STUDENT_REG_VAR: STUDENT_REG_MARKER_VAR,
    MONTHLY_AGE_VAR: MONTHLY_AGE_MARKER_VAR,
    AGE_VAR: AGE_MARKER_VAR,
    ABD_VAR: ABD_MARKER_VAR,
    MC_ELIG_VAR: MC_ELIG_MARKER_VAR,
    MC_ENR_VAR: MC_ENR_MARKER_VAR,
    SSI_SGA_VAR: SSI_SGA_MARKER_VAR,
    SSI_DIS_VAR: SSI_DIS_MARKER_VAR,
    COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_MARKER_VAR,
    INDIVIDUAL_COUNTABLE_INCOME_VAR: INDIVIDUAL_COUNTABLE_INCOME_MARKER_VAR,
    GROSS_U_VAR: GROSS_U_MARKER_VAR,
    GROSS_E_VAR: GROSS_E_MARKER_VAR,
    SS_VAR: SS_MARKER_VAR,
    **{c_v: SS_MARKER_VAR for c_v in SS_COMPONENT_VARS},
    CR_VAR: CR_MARKER_VAR,
    CS_CR_VAR: CS_CR_MARKER_VAR,
    CSRA_VAR: CSRA_MARKER_VAR,
    MMMNA_VAR: MMMNA_MARKER_VAR,
    STATE_LOCAL_AID_VAR: STATE_LOCAL_AID_MARKER_VAR,
    INITIAL_DETERMINATION_VAR: INITIAL_DETERMINATION_MARKER_VAR,
}
EXPLICIT_MONTH_MARKER_MAP = {
    k: v for k, v in _ALL_MARKER_MAP.items() if k not in _YEAR_MARKER_VARS
}

_SPARSE_SIBLINGS = (
    COUNTABLE_INCOME_VAR,
    INDIVIDUAL_COUNTABLE_INCOME_VAR,
    COST_OF_CARE_VAR,
    MMMNA_VAR,
)


def _register_sim_input_var(sim, var_name):
    if sim is None:
        return
    iv = getattr(sim, "input_variables", None)
    if isinstance(iv, (set, list)):
        if getattr(sim, "_ltss_own_input_vars_id", None) != id(sim):
            iv = type(iv)(iv)
            sim.input_variables = iv
            sim._ltss_own_input_vars_id = id(sim)
        if isinstance(iv, set):
            iv.add(var_name)
        elif var_name not in iv:
            iv.append(var_name)


def is_var_abolished(parameters, target_period, var_name):
    """Return True iff gov.abolitions.<var_name> is active at target_period."""
    try:
        ab = parameters(target_period).gov.abolitions
        return var_name in ab and bool(ab[var_name])
    except Exception:
        return False


def is_var_inactive(sim, parameters, target_period, var_name):
    """Return True iff var_name is abolished via parameters or neutralized/deleted structurally."""
    if is_var_abolished(parameters, target_period, var_name):
        return True
    if sim is not None and not hasattr(sim, "tax_benefit_system"):
        sim = getattr(sim, "simulation", None)
    if sim is not None:
        v_obj = sim.tax_benefit_system.variables.get(var_name)
        if (
            v_obj is None
            or getattr(v_obj, "is_neutralized", False)
            or getattr(v_obj, "is_deleted", False)
        ):
            return True
    return False


def receives_ssi_for_period(person, period, branch_name="default"):
    """Read receives_ssi for the specific target month without letting a
    prior-month receives_ssi=True input silently carry forward across months."""
    sim = getattr(person, "simulation", None)
    if sim is None or "receives_ssi" not in sim.tax_benefit_system.variables:
        return np.zeros(person.count, dtype=bool)
    h = person.get_holder("receives_ssi")
    if h is None:
        return np.zeros(person.count, dtype=bool)
    in_ps = set(h.get_input_periods(branch_name=branch_name))
    known_ps = set(h.get_known_periods(branch_name=branch_name))
    if not in_ps:
        return np.asarray(person("receives_ssi", period), dtype=bool)
    if period in (in_ps & known_ps) or period.this_year in (in_ps & known_ps):
        return np.asarray(person("receives_ssi", period), dtype=bool)
    return np.zeros(person.count, dtype=bool)


def resolve_ssdi_monthly_amount64(person, period, branch_name="default"):
    """Resolve each person's exact monthly SSDI amount (float64) for `period`.

    Distinguishes three Core storage forms that otherwise collapse to `year:YYYY-MM`:
    1. Monthly inputs (e.g. `{"2026-07": 1000}` or explicit zero `{"2026-07": 0}`):
       apply ONLY to that specific month (never leaking into August) and use the
       exact monthly dollar amount (overriding annual SSDI even when $0).
    2. Rolling-year inputs (e.g. `{"year:2026-07": 12000}`): cover the 12-month
       span `[start, stop]` and divide by 12 (`$1,000/month`).
    3. Calendar-year inputs or formula/reformed annual SSDI (e.g. `{"2026": 12000}`):
       divide by 12 (`$1,000/month`).
    """
    n_p = person.count
    year = period.this_year
    sim = getattr(person, "simulation", None)
    if (
        sim is None
        or "social_security_disability" not in sim.tax_benefit_system.variables
    ):
        return np.zeros(n_p, dtype=np.float64)

    def _rec_cents(vals):
        a32 = np.asarray(vals, dtype=np.float32)
        a64 = a32.astype(np.float64)
        rnd = np.round(a64, 2)
        hulp = 0.5 * np.spacing(np.abs(a32)).astype(np.float64)
        return np.where(np.abs(a64 - rnd) <= hulp * 1.01, rnd, a64)

    ssdi_h = person.get_holder("social_security_disability")
    if ssdi_h is None:
        return _rec_cents(person("social_security_disability", year)) / 12.0
    # Batch 13 R11 P1 #6: honor neutralized or formula-reformed public SSDI
    # (never let a sidecar monthly override outlive neutralization or a reform).
    if getattr(ssdi_h.variable, "is_neutralized", False):
        return np.zeros(n_p, dtype=np.float64)
    if _is_reformed_in_tbs(
        getattr(sim, "tax_benefit_system", None), "social_security_disability", period
    ):
        ssdi_ent_yr_r = np.asarray(
            person("social_security_disability_entitlement_year", year),
            dtype=np.int64,
        )
        ssdi_ent_mo_r = np.asarray(
            person("social_security_disability_entitlement_month", year),
            dtype=np.int64,
        )
        ent_ok_r = (
            (ssdi_ent_yr_r <= 0)
            | (ssdi_ent_yr_r < period.start.year)
            | (
                (ssdi_ent_yr_r == period.start.year)
                & (ssdi_ent_mo_r <= period.start.month)
            )
        )
        ended_r = np.asarray(
            person("medicaid_ltss_ssdi_entitlement_ended", period), dtype=bool
        )
        if getattr(ssdi_h.variable, "definition_period", None) == pe_periods.MONTH:
            reformed_mo = _rec_cents(person("social_security_disability", period))
        else:
            reformed_mo = _rec_cents(person("social_security_disability", year)) / 12.0
        return np.where(
            ent_ok_r & (~ended_r),
            reformed_mo,
            0.0,
        )

    from policyengine_us.tools.social_security_inputs import (
        _physical_periods,
        _physical_value,
        _source_branches,
    )

    try:
        src_branches = _source_branches(sim, branch_name)
    except Exception:
        src_branches = (branch_name,)
    phys_ps = set(_physical_periods(ssdi_h)) | set(
        ssdi_h.get_input_periods(branch_name=branch_name)
    )

    def _read_phys64(p_store):
        val_obj = _physical_value(ssdi_h, p_store, src_branches)
        arr = val_obj.array if val_obj is not None else None
        if arr is None:
            arr = ssdi_h.get_array(p_store, branch_name=branch_name)
        if arr is None:
            return None
        return np.broadcast_to(_rec_cents(arr), (n_p,)).copy()

    month_mask = np.zeros(n_p, dtype=bool)
    month_val = np.zeros(n_p, dtype=np.float64)
    roll_mask = np.zeros(n_p, dtype=bool)
    roll_val = np.zeros(n_p, dtype=np.float64)
    cal_mask = np.zeros(n_p, dtype=bool)
    cal_val = np.zeros(n_p, dtype=np.float64)
    classified_phys = set()

    # 1. Inspect initial situation / builder inputs per person (exact keys
    # before Core maps monthly keys like "2026-07" onto "year:2026-07").
    ssdi_by_pid = getattr(sim, "_ltss_builder_ssdi_input", None)
    if not isinstance(ssdi_by_pid, dict):
        sit_raw = getattr(sim, "situation_input", None)
        sit_people = sit_raw.get("people", {}) if isinstance(sit_raw, dict) else {}
        if isinstance(sit_people, dict):
            ssdi_by_pid = {
                pid: p_d.get("social_security_disability")
                for pid, p_d in sit_people.items()
                if isinstance(p_d, dict)
                and isinstance(p_d.get("social_security_disability"), dict)
            }
        else:
            ssdi_by_pid = {}
    # Collect deleted SSDI periods across visible ancestor chain so a deleted
    # constructor monthly/rolling input is ignored on the deleting clone/branch
    # while leaving the original simulation intact.
    anc_chain = []
    cur_s = sim
    seen_s = set()
    while cur_s is not None and id(cur_s) not in seen_s:
        seen_s.add(id(cur_s))
        anc_chain.append(cur_s)
        cur_s = getattr(cur_s, "parent_branch", None)
    vis_bns = set(src_branches)
    deleted_ssdi_ps = set()
    _del_src_objs = (
        [sim]
        if getattr(sim, "_ltss_ssdi_fork_initialized", False)
        else list(reversed(anc_chain))
    )
    for s_obj in _del_src_objs:
        del_s = getattr(s_obj, "_ltss_ssdi_deleted_periods", None)
        if isinstance(del_s, set):
            for del_bn, del_p in del_s:
                if del_bn in vis_bns or getattr(
                    sim, "_ltss_ssdi_fork_initialized", False
                ):
                    deleted_ssdi_ps.add(del_p)

    has_sit_monthly_only = np.zeros(n_p, dtype=bool)
    has_sit_cal_this_yr = np.zeros(n_p, dtype=bool)
    mo_phys_slots_vis = set()
    sit_year_slots = set()
    person_year_slots = {}
    pids = list(getattr(person, "ids", ()))
    if ssdi_by_pid and len(pids) == n_p:
        for pid in pids:
            ssdi_spec_y = ssdi_by_pid.get(pid)
            if not isinstance(ssdi_spec_y, dict):
                continue
            _py_set = set()
            for ky_raw, vy_raw in ssdi_spec_y.items():
                if vy_raw is None:
                    continue
                try:
                    py_k = pe_periods.period(str(ky_raw))
                except Exception:
                    continue
                if py_k.unit == pe_periods.YEAR and py_k not in deleted_ssdi_ps:
                    try:
                        _py_st = ssdi_h._storage_period(py_k)
                    except Exception:
                        _py_st = py_k
                    sit_year_slots.add(_py_st)
                    _py_set.add(_py_st)
            if _py_set:
                person_year_slots[pid] = _py_set
        gen_roll_ctor = getattr(sim, "_ltss_ssdi_genuine_rolling", None)
        _roll_ctor_best = {}
        for i_p, pid in enumerate(pids):
            ssdi_spec = ssdi_by_pid.get(pid)
            if not isinstance(ssdi_spec, dict):
                continue
            _p_yr_sl = person_year_slots.get(pid, ())
            for k_raw, v_raw in ssdi_spec.items():
                if v_raw is None:
                    continue
                try:
                    p_k = pe_periods.period(str(k_raw))
                except Exception:
                    continue
                if p_k.unit == pe_periods.MONTH:
                    p_mo_store = pe_periods.Period((pe_periods.YEAR, p_k.start, 1))
                    # Core writes MONTH before YEAR, so a same-person YEAR input
                    # on the identical physical slot overwrites the MONTH input
                    # regardless of dictionary key order (Batch 13 R19 P1 #1).
                    if p_mo_store in _p_yr_sl:
                        continue
                    has_sit_monthly_only[i_p] = True
                    if p_mo_store not in sit_year_slots and not (
                        isinstance(gen_roll_ctor, set)
                        and any((rb, p_mo_store) in gen_roll_ctor for rb in vis_bns)
                    ):
                        mo_phys_slots_vis.add(p_mo_store)
                elif p_k.unit == pe_periods.YEAR and p_k.start <= year.stop:
                    has_sit_cal_this_yr[i_p] = True
                is_del_pk = (
                    p_k in deleted_ssdi_ps
                    or (
                        p_k.unit == pe_periods.MONTH
                        and p_k.this_year in deleted_ssdi_ps
                    )
                    or (
                        p_k.unit == pe_periods.YEAR
                        and p_k == year
                        and year in deleted_ssdi_ps
                    )
                )
                if is_del_pk:
                    if p_k.unit == pe_periods.MONTH:
                        p_del_store = pe_periods.Period((pe_periods.YEAR, p_k.start, 1))
                        gen_roll_d = getattr(sim, "_ltss_ssdi_genuine_rolling", None)
                        if not (
                            isinstance(gen_roll_d, set)
                            and any((rb, p_del_store) in gen_roll_d for rb in vis_bns)
                        ):
                            classified_phys.add(p_del_store)
                    else:
                        classified_phys.add(p_k)
                    continue
                if p_k.unit == pe_periods.MONTH:
                    p_store = pe_periods.Period((pe_periods.YEAR, p_k.start, 1))
                else:
                    try:
                        p_store = ssdi_h._storage_period(p_k)
                    except Exception:
                        p_store = p_k
                if p_store not in phys_ps and p_k not in phys_ps:
                    continue
                p_arr = _read_phys64(p_store if p_store in phys_ps else p_k)
                if p_arr is None:
                    continue
                classified_phys.add(p_store if p_store in phys_ps else p_k)
                if isinstance(v_raw, numbers.Real) and not isinstance(v_raw, bool):
                    v_i = float(v_raw)
                else:
                    v_i = float(p_arr[i_p])
                if p_k.unit == pe_periods.MONTH:
                    if p_k == period:
                        month_mask[i_p] = True
                        month_val[i_p] = v_i
                elif p_k.unit == pe_periods.YEAR and (
                    p_k.start != p_k.this_year.start or int(p_k.size) > 1
                ):
                    if p_k.start <= period.start and p_k.stop >= period.stop:
                        _rk_prec = (p_k.start, -int(p_k.size))
                        if (
                            i_p not in _roll_ctor_best
                            or _rk_prec >= _roll_ctor_best[i_p]
                        ):
                            _roll_ctor_best[i_p] = _rk_prec
                            roll_mask[i_p] = True
                            roll_val[i_p] = v_i / (12.0 * max(int(p_k.size), 1))
                elif p_k.unit == pe_periods.YEAR and p_k == year:
                    cal_mask[i_p] = True
                    cal_val[i_p] = v_i / (12.0 * max(int(p_k.size), 1))

    # Check calculated annual SSDI so calendar-year rows honor Social Security
    # benefit reforms (parameter or formula reforms, e.g., 25% benefit increase)
    # rather than pinning to raw pre-reform situation values.
    if np.any(cal_mask):
        ann_calc_mo = _rec_cents(person("social_security_disability", year)) / 12.0
        cal_val = np.where(cal_mask, ann_calc_mo, cal_val)

    # 2. Overlay post-build set_input exact-period records. Forked branches
    # receive an isolated snapshot at get_branch() time so subsequent parent
    # writes never bleed into an already-forked child and child deletions never
    # reload parent overrides (Batch 13 R11 P1 #2).
    _exact_src_objs = (
        [sim]
        if getattr(sim, "_ltss_ssdi_fork_initialized", False)
        else list(reversed(anc_chain))
    )
    for s_obj in _exact_src_objs:
        # Mark any physical rolling-year slots created by runtime single-month
        # SSDI writes as already classified so step 3 never leaks an October
        # monthly write into November-September as a rolling-year $X/12 input.
        mo_phys_slots = getattr(s_obj, "_ltss_ssdi_monthly_phys_slots", None)
        if isinstance(mo_phys_slots, set):
            for mp_bn, mp_store in mo_phys_slots:
                if (
                    not getattr(sim, "_ltss_ssdi_fork_initialized", False)
                    and mp_bn in vis_bns
                ) or (
                    getattr(sim, "_ltss_ssdi_fork_initialized", False)
                    and mp_bn == branch_name
                ):
                    classified_phys.add(mp_store)
                    mo_phys_slots_vis.add(mp_store)
        rec_map = getattr(s_obj, "_ltss_ssdi_exact_inputs", None)
        if not isinstance(rec_map, dict):
            continue
        _rec_items_sorted = sorted(
            rec_map.items(),
            key=lambda kv: (
                getattr(kv[0][1], "start", None) or period.start,
                -int(getattr(kv[0][1], "size", 1) or 1),
            ),
        )
        for (rec_bn, p_k), rec_arr in _rec_items_sorted:
            if (
                not getattr(sim, "_ltss_ssdi_fork_initialized", False)
                and rec_bn not in vis_bns
            ):
                continue
            if (
                getattr(sim, "_ltss_ssdi_fork_initialized", False)
                and rec_bn != branch_name
            ):
                continue
            if p_k in deleted_ssdi_ps:
                continue
            if p_k.unit == pe_periods.MONTH:
                # Runtime monthly SSDI overrides are stored exclusively in
                # _ltss_ssdi_exact_inputs without mutating Core's annual or
                # rolling-year physical slots, so a January-only or October-only
                # write never leaks into other months or collides with annual
                # SSDI / social_security_disability_reported.
                if p_k == period:
                    arr_b = np.broadcast_to(
                        np.asarray(rec_arr, dtype=np.float64), (n_p,)
                    )
                    month_mask[:] = True
                    month_val[:] = arr_b
                continue
            try:
                p_store = ssdi_h._storage_period(p_k)
            except Exception:
                p_store = p_k
            if p_store not in phys_ps and p_k not in phys_ps:
                continue
            classified_phys.add(p_store if p_store in phys_ps else p_k)
            arr_b = np.broadcast_to(np.asarray(rec_arr, dtype=np.float64), (n_p,))
            if p_k.unit == pe_periods.YEAR and (
                p_k.start != p_k.this_year.start or int(p_k.size) > 1
            ):
                if p_k.start <= period.start and p_k.stop >= period.stop:
                    roll_mask[:] = True
                    roll_val[:] = arr_b / (12.0 * max(int(p_k.size), 1))
            elif p_k.unit == pe_periods.YEAR and p_k == year:
                cal_mask[:] = True
                cal_val[:] = arr_b / (12.0 * max(int(p_k.size), 1))

    # 3. Handle any remaining unclassified physical periods (e.g. direct
    # low-level storage writes without situation_input or set_input).
    for p_in in sorted(
        phys_ps,
        key=lambda p: (p.start, -int(getattr(p, "size", 1) or 1)),
        reverse=True,
    ):
        if p_in in classified_phys or p_in in deleted_ssdi_ps:
            continue
        if (
            p_in.unit == pe_periods.YEAR
            and p_in.start == year.start
            and int(p_in.size) == 1
        ):
            continue
        if not (p_in.start <= period.start and p_in.stop >= period.stop):
            continue
        arr64 = _read_phys64(p_in)
        if arr64 is None:
            continue
        unmatched = ~month_mask & ~roll_mask & (arr64 != 0.0)
        if np.any(unmatched):
            if p_in.unit == pe_periods.YEAR:
                roll_val = np.where(
                    unmatched, arr64 / (12.0 * max(int(p_in.size), 1)), roll_val
                )
                roll_mask |= unmatched
            else:
                month_val = np.where(unmatched, arr64, month_val)
                month_mask |= unmatched

    # 4. Fallback for rows with neither monthly, rolling-year, nor classified
    # calendar-year input. Preserve independent annual
    # social_security_disability_reported for `year` (even if another year or a
    # deleted single month had a public SSDI override — Batch 13 R12 P1 #1),
    # while suppressing both auto-copied constructor monthly-only leaks AND
    # cross-year auto-carry-over/uprating of synthetic runtime monthly physical
    # slots (e.g., an October 2026 write stored on `year:2026-10` must NEVER
    # uprate/carry over into 2027 months — Batch 13 R14 P1 #1).
    _in_ps_ssdi = set(ssdi_h.get_input_periods(branch_name=branch_name))
    _non_mo_phys_le_yr = [
        p_in
        for p_in in _in_ps_ssdi
        if p_in not in mo_phys_slots_vis
        and p_in not in deleted_ssdi_ps
        and p_in.start <= year.stop
    ]
    _mo_phys_le_yr = [mp for mp in mo_phys_slots_vis if mp.start <= year.stop]
    _latest_non_mo_start = (
        max(p_in.start for p_in in _non_mo_phys_le_yr) if _non_mo_phys_le_yr else None
    )
    _mo_phys_shadows_ssdi = bool(_mo_phys_le_yr) and (
        _latest_non_mo_start is None
        or max(mp.start for mp in _mo_phys_le_yr) >= _latest_non_mo_start
    )
    has_indep_rep_le_yr = np.zeros(n_p, dtype=bool)
    _sit_rep_src = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    if not isinstance(_sit_rep_src, dict):
        for _anc_r in anc_chain[1:]:
            _cand_r = getattr(_anc_r, "situation_input", None) or getattr(
                _anc_r, "_ltss_builder_input", None
            )
            if isinstance(_cand_r, dict):
                _sit_rep_src = _cand_r
                break
    sit_ppl_rep = (
        _sit_rep_src.get("people", {}) if isinstance(_sit_rep_src, dict) else {}
    )
    _indep_rep_ps_vis = set()
    if sit_ppl_rep and len(pids) == n_p:
        for i_r, pid_r in enumerate(pids):
            pd_r = sit_ppl_rep.get(pid_r)
            if not isinstance(pd_r, dict):
                continue
            rep_spec = pd_r.get("social_security_disability_reported")
            if isinstance(rep_spec, dict):
                for kr_raw, vr_raw in rep_spec.items():
                    if vr_raw is None:
                        continue
                    try:
                        pr_k = pe_periods.period(str(kr_raw))
                    except Exception:
                        continue
                    _indep_rep_ps_vis.add(pr_k)
                    if pr_k.start <= year.stop:
                        has_indep_rep_le_yr[i_r] = True
            elif rep_spec is not None:
                has_indep_rep_le_yr[i_r] = True
    for s_obj_r in _exact_src_objs:
        ss_set_r = getattr(s_obj_r, "_ltss_ss_set_inputs", None)
        if isinstance(ss_set_r, set):
            for s_bn_r, s_vn_r, s_p_r in ss_set_r:
                if s_vn_r == "social_security_disability_reported" and (
                    s_bn_r in vis_bns
                    or getattr(sim, "_ltss_ssdi_fork_initialized", False)
                ):
                    _indep_rep_ps_vis.add(s_p_r)
                    if s_p_r.start <= year.stop:
                        has_indep_rep_le_yr[:] = True
    # Also inspect `social_security_disability_reported`'s own holder input
    # periods (excluding synthetic monthly physical slots) so SimulationBuilder /
    # YAML runs without `situation_input` still preserve independent future-year
    # reported SSDI (e.g. Oct 2026 public SSDI + 2027 reported SSDI -> $1,000 in
    # Jan 2027; Batch 13 R21).
    try:
        _rep_h_ind = sim.get_holder("social_security_disability_reported")
    except Exception:
        _rep_h_ind = None
    if _rep_h_ind is not None:
        for _rp_in in _rep_h_ind.get_input_periods(branch_name=branch_name):
            if _rp_in in mo_phys_slots_vis or _rp_in in deleted_ssdi_ps:
                continue
            _indep_rep_ps_vis.add(_rp_in)
            if _rp_in.start <= year.stop:
                _rp_arr = _rep_h_ind.get_array(_rp_in, branch_name=branch_name)
                if _rp_arr is not None:
                    has_indep_rep_le_yr |= np.asarray(_rp_arr, dtype=np.float64) != 0.0
    _rep_h_fb = (
        person.get_holder("social_security_disability_reported")
        if sim is not None
        and "social_security_disability_reported" in sim.tax_benefit_system.variables
        else None
    )

    def _apply_ssdi_benefit_levers(val_arr, yr_p):
        out_v = val_arr
        for _bf_name in (
            "social_security_disability_joint_cola_factor",
            "social_security_disability_pia_ratio_factor",
            "social_security_across_the_board_factor",
            "social_security_disability_payable_factor",
        ):
            if _bf_name in sim.tax_benefit_system.variables:
                out_v = out_v * np.asarray(person(_bf_name, yr_p), dtype=np.float64)
        return out_v

    # Batch 13 R17 P1 #4: Honor genuine rolling-year social_security_disability_reported
    # periods covering `period` (e.g., standalone Oct-start `year:2026-10: 12000`
    # queried in Oct/Nov 2026 or Jan 2027) AND apply SSA benefit-lever factors
    # (and COLA uprating when crossing into a later calendar year such as Jan 2027).
    if _rep_h_fb is not None:
        _rep_roll_cand = [
            p_r
            for p_r in _rep_h_fb.get_input_periods(branch_name=branch_name)
            if p_r.unit == pe_periods.YEAR
            and (p_r.start != p_r.this_year.start or int(p_r.size) > 1)
            and (p_r not in mo_phys_slots_vis or p_r in _indep_rep_ps_vis)
            and p_r not in deleted_ssdi_ps
            and p_r.start <= period.start
            and p_r.stop >= period.stop
        ]
        for p_rr in sorted(_rep_roll_cand, key=lambda x: x.start, reverse=True):
            rr_arr = _rep_h_fb.get_array(p_rr, branch_name=branch_name)
            if rr_arr is None:
                continue
            rr_val64 = _rec_cents(rr_arr)
            if p_rr.start.year != year.start.year:
                rep_v_rr = sim.tax_benefit_system.variables.get(
                    "social_security_disability_reported"
                )
                up_path_rr = (
                    getattr(rep_v_rr, "uprating", None) if rep_v_rr else None
                ) or getattr(ssdi_h.variable, "uprating", None)
                if up_path_rr:
                    try:
                        p_up_rr = sim.tax_benefit_system.parameters.get_child(
                            up_path_rr
                        )
                        v_to_rr = float(p_up_rr(year.start))
                        v_from_rr = float(p_up_rr(p_rr.start))
                        if v_from_rr != 0.0:
                            rr_val64 = rr_val64 * (v_to_rr / v_from_rr)
                    except Exception:
                        pass
            rr_val64 = _apply_ssdi_benefit_levers(rr_val64, year)
            rr_mo = rr_val64 / (12.0 * max(int(p_rr.size), 1))
            # Batch 13 R18 P1 #3: Check per-person explicit presence at `p_rr`
            # (not `rr_val64 != 0.0`) so a newer rolling $0 report for person 0
            # overrides an older $12,000 rolling report while person 1 keeps theirs.
            _rr_exp_m = None
            _rt_rep_ss = getattr(sim, "_ltss_ss_set_inputs", None)
            if isinstance(_rt_rep_ss, set) and any(
                _svn == "social_security_disability_reported"
                and _sp == p_rr
                and _sbn in {branch_name, "default"}
                for (_sbn, _svn, _sp) in _rt_rep_ss
            ):
                _rr_exp_m = np.ones(person.count, dtype=bool)
            else:
                _sit_rr = getattr(sim, "situation_input", None)
                _b_rep_rr = getattr(sim, "_ltss_builder_ssdi_reported_input", None)
                _b_ord_rr = getattr(sim, "_ltss_builder_people_order", None)
                if _sit_rr is None and _b_rep_rr is None:
                    _cur_sr = getattr(sim, "parent_branch", None)
                    _seen_sr = {id(sim)}
                    while _cur_sr is not None and id(_cur_sr) not in _seen_sr:
                        _seen_sr.add(id(_cur_sr))
                        _cs_r = getattr(_cur_sr, "situation_input", None)
                        if isinstance(_cs_r, dict):
                            _sit_rr = _cs_r
                            break
                        _cb_r = getattr(
                            _cur_sr, "_ltss_builder_ssdi_reported_input", None
                        )
                        if isinstance(_cb_r, dict):
                            _b_rep_rr = _cb_r
                            _b_ord_rr = getattr(
                                _cur_sr, "_ltss_builder_people_order", None
                            )
                            break
                        _cur_sr = getattr(_cur_sr, "parent_branch", None)
                if isinstance(_sit_rr, dict) and isinstance(
                    _sit_rr.get("people"), dict
                ):
                    _p_keys_rr = list(_sit_rr["people"].keys())

                    def _get_rm_rr(_k):
                        _pd = _sit_rr["people"].get(_k)
                        return (
                            _pd.get("social_security_disability_reported")
                            if isinstance(_pd, dict)
                            else None
                        )

                elif isinstance(_b_rep_rr, dict) and _b_ord_rr:
                    _p_keys_rr = list(_b_ord_rr)

                    def _get_rm_rr(_k):
                        return _b_rep_rr.get(_k)

                else:
                    _p_keys_rr = None
                if _p_keys_rr and (person.count % len(_p_keys_rr)) == 0:
                    _fl_rr = []
                    for _pk_rr in _p_keys_rr:
                        _rm_rr = _get_rm_rr(_pk_rr)
                        _hit_rr = False
                        if isinstance(_rm_rr, dict):
                            for _rk_rr, _rv_rr in _rm_rr.items():
                                if _rv_rr is None:
                                    continue
                                try:
                                    if pe_periods.period(str(_rk_rr)) == p_rr:
                                        _hit_rr = True
                                        break
                                except Exception:
                                    pass
                        _fl_rr.append(_hit_rr)
                    _bm_rr = np.asarray(_fl_rr, dtype=bool)
                    if np.any(_bm_rr):
                        _rep_rr = person.count // len(_p_keys_rr)
                        _rr_exp_m = np.tile(_bm_rr, _rep_rr) if _rep_rr > 1 else _bm_rr
            if _rr_exp_m is None:
                _rr_exp_m = rr_val64 != 0.0
            unm_rr = ~month_mask & ~roll_mask & ~cal_mask & _rr_exp_m
            if np.any(unm_rr):
                roll_val = np.where(unm_rr, rr_mo, roll_val)
                roll_mask |= unm_rr

    _rep_in_ps_le_yr = (
        [
            p_r
            for p_r in _rep_h_fb.get_input_periods(branch_name=branch_name)
            if p_r.start <= year.stop
            and (p_r not in mo_phys_slots_vis or p_r in _indep_rep_ps_vis)
            and p_r not in deleted_ssdi_ps
        ]
        if _rep_h_fb is not None
        else []
    )
    # Only suppress fallback when NO genuine non-monthly SSDI input and NO
    # genuine reported annual SSDI input exists on or before `year`
    # (Batch 13 R15 P1 #2: adding a one-month override such as October 2026
    # must NEVER erase genuine 2026 annual SSDI uprating into 2027).
    _has_gen_non_mo_ann = bool(_non_mo_phys_le_yr) or bool(_rep_in_ps_le_yr)
    _mo_phys_blocks_fb = _mo_phys_shadows_ssdi and (not _has_gen_non_mo_ann)
    suppress_fb = (
        has_sit_monthly_only & (~has_sit_cal_this_yr) & (~has_indep_rep_le_yr)
    ) | (((year in deleted_ssdi_ps) | _mo_phys_blocks_fb) & (~has_indep_rep_le_yr))
    need_fallback = ~month_mask & ~roll_mask & ~cal_mask & ~suppress_fb
    if np.any(need_fallback):
        if _mo_phys_shadows_ssdi and _has_gen_non_mo_ann:
            # Uprate directly from the latest genuine non-monthly SSDI (or
            # reported SSDI) input so synthetic year:YYYY-MM monthly slots
            # copied into ssdi_h / rep_h never shadow 2026->2027 uprating.
            _cand_gen = [(p_i, ssdi_h) for p_i in _non_mo_phys_le_yr] + [
                (p_r, _rep_h_fb) for p_r in _rep_in_ps_le_yr
            ]
            p_gen, h_gen = max(
                _cand_gen,
                key=lambda item: (
                    item[0].start,
                    item[1] is ssdi_h,
                ),
            )
            gen_arr = h_gen.get_array(p_gen, branch_name=branch_name)
            if gen_arr is not None:
                gen_val64 = _rec_cents(gen_arr)
                if p_gen != year:
                    rep_v = sim.tax_benefit_system.variables.get(
                        "social_security_disability_reported"
                    )
                    up_path = (
                        getattr(h_gen.variable, "uprating", None)
                        or getattr(ssdi_h.variable, "uprating", None)
                        or (getattr(rep_v, "uprating", None) if rep_v else None)
                    )
                    if up_path:
                        try:
                            p_up = sim.tax_benefit_system.parameters.get_child(up_path)
                            v_to = float(p_up(year.start))
                            v_from = float(p_up(p_gen.start))
                            if v_from != 0.0:
                                gen_val64 = gen_val64 * (v_to / v_from)
                        except Exception:
                            pass
                # Batch 13 R16/R17 P1 #4: When falling back to reported annual
                # SSDI, apply SSA benefit-lever factors so reforms (e.g. 0.5
                # benefit factor in 2027) are honored identically.
                if h_gen is _rep_h_fb:
                    gen_val64 = _apply_ssdi_benefit_levers(gen_val64, year)
                ann_fb = np.where(need_fallback, gen_val64 / 12.0, 0.0)
            else:
                ann_fb = np.zeros(n_p, dtype=np.float64)
        elif _mo_phys_shadows_ssdi:
            rep_fb64 = _apply_ssdi_benefit_levers(
                _rec_cents(person("social_security_disability_reported", year)), year
            )
            ann_fb = np.where(need_fallback, rep_fb64 / 12.0, 0.0)
        else:
            ann_fb = np.where(
                need_fallback,
                _rec_cents(person("social_security_disability", year)) / 12.0,
                0.0,
            )
    else:
        ann_fb = np.zeros(n_p, dtype=np.float64)

    # Gate annual-fallback SSDI (calendar-year or fallback, NOT explicit monthly
    # or rolling-year overrides) against known entitlement start/end dates so
    # annual SSDI starting in August is not counted as July income (20 C.F.R.
    # § 416.1123(a)).
    ssdi_ent_yr = np.asarray(
        person("social_security_disability_entitlement_year", year),
        dtype=np.int64,
    )
    ssdi_ent_mo = np.asarray(
        person("social_security_disability_entitlement_month", year),
        dtype=np.int64,
    )
    entitled_by_start = (
        (ssdi_ent_yr <= 0)
        | (ssdi_ent_yr < period.start.year)
        | ((ssdi_ent_yr == period.start.year) & (ssdi_ent_mo <= period.start.month))
    )
    ssdi_ended = np.asarray(
        person("medicaid_ltss_ssdi_entitlement_ended", period), dtype=bool
    )
    ann_active = entitled_by_start & (~ssdi_ended)
    eff_cal = np.where(ann_active, cal_val, 0.0)
    eff_fb = np.where(ann_active, ann_fb, 0.0)

    res = np.where(
        month_mask,
        month_val,
        np.where(roll_mask, roll_val, np.where(cal_mask, eff_cal, eff_fb)),
    )
    return np.maximum(res, 0.0)


def _scalar_residual(value):
    if value is None or isinstance(value, bool):
        return 0.0
    if isinstance(value, numbers.Real):
        v64 = float(value)
        if not np.isfinite(v64):
            return 0.0
        v32 = float(np.float32(v64))
        return float(np.float32(v64 - v32))
    return 0.0


def _to_float64_array(value):
    arr64 = np.asarray(value, dtype=np.float64)
    if arr64.ndim == 0:
        return arr64.reshape(1)
    return arr64


def compute_ltss_month_age(
    person,
    period,
    branch_name="default",
    calendar_month_attainment=False,
):
    """Return (effective_month_age_float, age_explicitly_supplied_bool) per person.

    Per-person age resolution that avoids mixed-batch bleed when one person
    supplies monthly_age, birth_year/birth_month/birth_day, or annual age:
      1. If monthly_age was explicitly supplied for this person in this month
         (tracked by medicaid_ltss_monthly_age_explicit_marker), honor it
         directly (including monthly_age=0 for an infant).
      2. Else if birth_year > 0 for this person, compute completed age as of
         the eligibility month using SSA 20 CFR § 416.120 / POMS GN 00302.400
         first-of-month attainment (born on day 1 or 2 of month M attains the
         birthday on the 1st of month M; born on day 3..31 attains in M+1;
         omitted birth_day defaults to 15), or within-calendar-month attainment
         when ``calendar_month_attainment=True`` (for MI BEM 240 p. 4 and
         WI MEH § 2.8.1).
      3. Else if annual age was explicitly supplied for this person, use annual
         age adjusted downward by 1 when birth_month/birth_day show the birthday
         falls after the attainment cutoff.
      4. Else default to 0 with age_supplied=False.
    """
    sim = getattr(person, "simulation", None)
    vars_map = sim.tax_benefit_system.variables if sim is not None else {}
    yr_t = period.this_year
    cur_yr = period.start.year
    cur_mo = period.start.month
    n_p = person.count

    def _prior_input_periods(holder_obj, target_yr):
        if holder_obj is None:
            return []
        in_ps = [
            ip
            for ip in holder_obj.get_input_periods(branch_name=branch_name)
            if ip.start <= target_yr.start
        ]
        return sorted(in_ps, key=lambda ip: (ip.start, ip.stop))

    age_h = person.get_holder("age") if "age" in vars_map else None
    age_mk_h = person.get_holder(AGE_MARKER_VAR) if AGE_MARKER_VAR in vars_map else None
    by_h = person.get_holder("birth_year") if "birth_year" in vars_map else None
    ss_bm_h = (
        person.get_holder("social_security_birth_month")
        if "social_security_birth_month" in vars_map
        else None
    )
    ss_bd_h = (
        person.get_holder("social_security_birth_day")
        if "social_security_birth_day" in vars_map
        else None
    )
    ma_h = person.get_holder("monthly_age") if "monthly_age" in vars_map else None
    ma_mk_h = (
        person.get_holder(MONTHLY_AGE_MARKER_VAR)
        if MONTHLY_AGE_MARKER_VAR in vars_map
        else None
    )

    age_in_ps = _prior_input_periods(age_h, yr_t)
    by_in_ps = _prior_input_periods(by_h, yr_t)
    ss_bm_in_ps = _prior_input_periods(ss_bm_h, yr_t)
    ss_bd_in_ps = _prior_input_periods(ss_bd_h, yr_t)

    age_arr = np.asarray(person("age", yr_t), dtype=np.float64).copy()
    row_has_age = np.zeros(n_p, dtype=bool)
    age_mk_in_ps = (
        set(age_mk_h.get_input_periods(branch_name=branch_name))
        if age_mk_h is not None
        else set()
    )
    for ip in age_in_ps:
        raw_age = age_h.get_array(ip, branch_name=branch_name)
        if raw_age is None:
            continue
        raw_age64 = np.asarray(raw_age, dtype=np.float64)
        if ip in age_mk_in_ps:
            m_arr = age_mk_h.get_array(ip, branch_name=branch_name)
            row_marked = (
                np.asarray(m_arr, dtype=bool)
                if m_arr is not None
                else np.ones(n_p, dtype=bool)
            )
        else:
            row_marked = np.ones(n_p, dtype=bool)
        yr_delta = float(cur_yr - ip.start.year)
        age_arr = np.where(row_marked, raw_age64 + yr_delta, age_arr)
        row_has_age = row_has_age | row_marked

    by_arr = np.zeros(n_p, dtype=np.float64)
    row_has_by = np.zeros(n_p, dtype=bool)
    for ip in by_in_ps:
        raw_by = (
            person("birth_year", yr_t)
            if ip == yr_t
            else by_h.get_array(ip, branch_name=branch_name)
        )
        if raw_by is None:
            continue
        raw_by64 = np.asarray(raw_by, dtype=np.float64)
        has_ip = raw_by64 > 0
        by_arr = np.where(has_ip, raw_by64, by_arr)
        row_has_by = row_has_by | has_ip

    bm_arr = (
        np.asarray(person("social_security_birth_month", yr_t), dtype=np.int64).copy()
        if ss_bm_h is not None
        else np.zeros(n_p, dtype=np.int64)
    )
    for ip in ss_bm_in_ps:
        raw_bm = ss_bm_h.get_array(ip, branch_name=branch_name)
        if raw_bm is None:
            continue
        raw_bm_i = np.asarray(raw_bm, dtype=np.int64)
        bm_arr = np.where(raw_bm_i > 0, raw_bm_i, bm_arr)
    if "birth_month" in vars_map:
        bm_alt_h = person.get_holder("birth_month")
        if bm_alt_h is not None and bool(
            bm_alt_h.get_input_periods(branch_name=branch_name)
        ):
            bm_alt = np.asarray(person("birth_month", yr_t), dtype=np.int64)
            bm_arr = np.where((bm_arr <= 0) & (bm_alt > 0), bm_alt, bm_arr)
    if "medicaid_ltss_birth_month" in vars_map:
        ltss_bm = np.asarray(
            person("medicaid_ltss_birth_month", period), dtype=np.int64
        )
        bm_arr = np.where(ltss_bm > 0, ltss_bm, bm_arr)

    bd_arr = (
        np.asarray(person("social_security_birth_day", yr_t), dtype=np.int64).copy()
        if ss_bd_h is not None
        else np.zeros(n_p, dtype=np.int64)
    )
    for ip in ss_bd_in_ps:
        raw_bd = ss_bd_h.get_array(ip, branch_name=branch_name)
        if raw_bd is None:
            continue
        raw_bd_i = np.asarray(raw_bd, dtype=np.int64)
        bd_arr = np.where(raw_bd_i > 0, raw_bd_i, bd_arr)
    if "birth_day" in vars_map:
        bd_alt_h = person.get_holder("birth_day")
        if bd_alt_h is not None and bool(
            bd_alt_h.get_input_periods(branch_name=branch_name)
        ):
            bd_alt = np.asarray(person("birth_day", yr_t), dtype=np.int64)
            bd_arr = np.where((bd_arr <= 0) & (bd_alt > 0), bd_alt, bd_arr)
    if "medicaid_ltss_birth_day" in vars_map:
        ltss_bd = np.asarray(person("medicaid_ltss_birth_day", period), dtype=np.int64)
        bd_arr = np.where(ltss_bd > 0, ltss_bd, bd_arr)

    has_bm = bm_arr > 0
    eff_bd = np.where(bd_arr > 0, bd_arr, 3)
    if calendar_month_attainment:
        before_bday = cur_mo < bm_arr
    else:
        before_bday = (cur_mo < bm_arr) | ((cur_mo == bm_arr) & (eff_bd > 2))

    by_age = float(cur_yr) - by_arr
    age_consistent_with_by = row_has_age & (
        (age_arr == by_age) | (age_arr == by_age - 1.0)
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

    ma_in = ma_h is not None and (
        period in set(ma_h.get_input_periods(branch_name=branch_name))
    )
    if ma_in:
        ma_arr = np.asarray(person("monthly_age", period), dtype=np.float64)
        if ma_mk_h is not None and period in set(
            ma_mk_h.get_input_periods(branch_name=branch_name)
        ):
            ma_m_arr = ma_mk_h.get_array(period, branch_name=branch_name)
            row_has_ma = (
                (ma_arr > 0) | np.asarray(ma_m_arr, dtype=bool)
                if ma_m_arr is not None
                else (ma_arr > 0)
            )
        else:
            row_has_ma = ma_arr > 0
        # Batch 13 R14 P1 #8: under calendar-month attainment (e.g., MO SPA
        # MO-24-0001 § B.1 19th-birthday-month CEC cutoff, MI aged attainment),
        # NEVER discard a valid reported `monthly_age` in favor of the default
        # age 40 when neither `birth_year` nor `age` was supplied. Only prefer
        # `ann_age` over `ma_arr` when `row_has_by` or `row_has_age` is known
        # (so `ann_age` is an actual supplied annual/DOB age), AND when neither
        # is supplied, bump a first-of-month pre-birthday `monthly_age` by +1
        # in the birth month (`cur_mo == bm_arr`) if either the next month's
        # `monthly_age` steps up by +1 or the prior month's `monthly_age` equals
        # `ma_arr` with an explicit mid-month birthday (`bd_arr > 1`).
        has_supplied_ann = row_has_by | row_has_age
        ma_cal_arr = ma_arr
        if calendar_month_attainment and np.any(
            row_has_ma & (~has_supplied_ann) & has_bm & (cur_mo == bm_arr)
        ):
            ma_in_ps_set = set(ma_h.get_input_periods(branch_name=branch_name))
            p_next_ma = period.offset(1, "month")
            p_prev_ma = period.offset(-1, "month")
            next_steps_up = np.zeros(n_p, dtype=bool)
            if p_next_ma in ma_in_ps_set:
                next_ma_raw = ma_h.get_array(p_next_ma, branch_name=branch_name)
                if next_ma_raw is not None:
                    next_ma64 = np.asarray(next_ma_raw, dtype=np.float64)
                    next_steps_up = np.floor(next_ma64) == (np.floor(ma_arr) + 1.0)
            prev_same_midmonth = np.zeros(n_p, dtype=bool)
            if p_prev_ma in ma_in_ps_set:
                prev_ma_raw = ma_h.get_array(p_prev_ma, branch_name=branch_name)
                if prev_ma_raw is not None:
                    prev_ma64 = np.asarray(prev_ma_raw, dtype=np.float64)
                    prev_same_midmonth = (np.floor(prev_ma64) == np.floor(ma_arr)) & (
                        bd_arr > 1
                    )
            bump_ma = (
                row_has_ma
                & (~has_supplied_ann)
                & has_bm
                & (cur_mo == bm_arr)
                & (next_steps_up | prev_same_midmonth)
            )
            ma_cal_arr = np.where(bump_ma, np.floor(ma_arr) + 1.0, ma_arr)
        use_ma_row = row_has_ma & (
            ~(calendar_month_attainment & has_bm & has_supplied_ann)
        )
        eff_age = np.where(use_ma_row, ma_cal_arr, ann_age)
    else:
        row_has_ma = np.zeros(n_p, dtype=bool)
        eff_age = ann_age

    age_supplied = row_has_ma | row_has_by | row_has_age
    return eff_age, age_supplied


def compute_ltss_medicare_age(person, p_target, base_age, branch_name="default"):
    """Compute per-person Medicare Part A attainment age under 42 CFR § 406.10.

    Scans all prior/current input periods (<= p_target.this_year) for
    birth_year, social_security_birth_month/birth_month,
    social_security_birth_day/birth_day, and age (incremented by year delta) so
    2025-supplied DOB/age and explicit monthly_age=64 alongside a July 1 65th
    birthday still grant Part A in the statutory attainment month.
    """
    yr_t = p_target.this_year
    sim_a = getattr(person, "simulation", None)
    mc_age = np.asarray(base_age, dtype=np.float64).copy()
    if sim_a is None:
        return mc_age
    sim_vars = sim_a.tax_benefit_system.variables
    n_p = person.count

    def _prior_input_periods(holder_obj, target_yr):
        if holder_obj is None:
            return []
        in_ps = [
            ip
            for ip in holder_obj.get_input_periods(branch_name=branch_name)
            if ip.start <= target_yr.start
        ]
        return sorted(in_ps, key=lambda ip: (ip.start, ip.stop))

    age_h = person.get_holder("age") if "age" in sim_vars else None
    age_m_h = person.get_holder(AGE_MARKER_VAR) if AGE_MARKER_VAR in sim_vars else None
    by_h = person.get_holder("birth_year") if "birth_year" in sim_vars else None
    ss_bm_h = (
        person.get_holder("social_security_birth_month")
        if "social_security_birth_month" in sim_vars
        else None
    )
    bm_h = person.get_holder("birth_month") if "birth_month" in sim_vars else None
    ss_bd_h = (
        person.get_holder("social_security_birth_day")
        if "social_security_birth_day" in sim_vars
        else None
    )
    bd_h = person.get_holder("birth_day") if "birth_day" in sim_vars else None

    age_arr = (
        np.asarray(person("age", yr_t), dtype=np.float64).copy()
        if "age" in sim_vars
        else np.zeros(n_p, dtype=np.float64)
    )
    row_has_age = np.zeros(n_p, dtype=bool)
    age_m_in_ps = (
        set(age_m_h.get_input_periods(branch_name=branch_name))
        if age_m_h is not None
        else set()
    )
    for ip in _prior_input_periods(age_h, yr_t):
        raw_age = age_h.get_array(ip, branch_name=branch_name)
        if raw_age is None:
            continue
        raw_age64 = np.asarray(raw_age, dtype=np.float64)
        if ip in age_m_in_ps:
            m_arr = age_m_h.get_array(ip, branch_name=branch_name)
            row_marked = (
                np.asarray(m_arr, dtype=bool)
                if m_arr is not None
                else np.ones(n_p, dtype=bool)
            )
        else:
            row_marked = np.ones(n_p, dtype=bool)
        yr_delta = float(yr_t.start.year - ip.start.year)
        age_arr = np.where(row_marked, raw_age64 + yr_delta, age_arr)
        row_has_age = row_has_age | row_marked

    by_arr = np.zeros(n_p, dtype=np.int64)
    row_has_by = np.zeros(n_p, dtype=bool)
    for ip in _prior_input_periods(by_h, yr_t):
        raw_by = (
            person("birth_year", yr_t)
            if ip == yr_t
            else by_h.get_array(ip, branch_name=branch_name)
        )
        if raw_by is None:
            continue
        raw_by_i = np.asarray(raw_by, dtype=np.int64)
        has_ip = raw_by_i > 0
        by_arr = np.where(has_ip, raw_by_i, by_arr)
        row_has_by = row_has_by | has_ip

    bm_arr = (
        np.asarray(person("social_security_birth_month", yr_t), dtype=np.int64).copy()
        if "social_security_birth_month" in sim_vars
        else np.zeros(n_p, dtype=np.int64)
    )
    for ip in _prior_input_periods(ss_bm_h, yr_t):
        raw_bm = ss_bm_h.get_array(ip, branch_name=branch_name)
        if raw_bm is None:
            continue
        raw_bm_i = np.asarray(raw_bm, dtype=np.int64)
        bm_arr = np.where(raw_bm_i > 0, raw_bm_i, bm_arr)
    if bm_h is not None:
        raw_bm_cur = np.asarray(person("birth_month", yr_t), dtype=np.int64)
        bm_arr = np.where(raw_bm_cur > 0, raw_bm_cur, bm_arr)
        for ip in _prior_input_periods(bm_h, yr_t):
            raw_bm = bm_h.get_array(ip, branch_name=branch_name)
            if raw_bm is None:
                continue
            raw_bm_i = np.asarray(raw_bm, dtype=np.int64)
            bm_arr = np.where(raw_bm_i > 0, raw_bm_i, bm_arr)

    bd_arr = (
        np.asarray(person("social_security_birth_day", yr_t), dtype=np.int64).copy()
        if "social_security_birth_day" in sim_vars
        else np.zeros(n_p, dtype=np.int64)
    )
    for ip in _prior_input_periods(ss_bd_h, yr_t):
        raw_bd = ss_bd_h.get_array(ip, branch_name=branch_name)
        if raw_bd is None:
            continue
        raw_bd_i = np.asarray(raw_bd, dtype=np.int64)
        bd_arr = np.where(raw_bd_i > 0, raw_bd_i, bd_arr)
    if bd_h is not None:
        raw_bd_cur = np.asarray(person("birth_day", yr_t), dtype=np.int64)
        bd_arr = np.where(raw_bd_cur > 0, raw_bd_cur, bd_arr)
        for ip in _prior_input_periods(bd_h, yr_t):
            raw_bd = bd_h.get_array(ip, branch_name=branch_name)
            if raw_bd is None:
                continue
            raw_bd_i = np.asarray(raw_bd, dtype=np.int64)
            bd_arr = np.where(raw_bd_i > 0, raw_bd_i, bd_arr)

    age_int = np.rint(age_arr).astype(np.int64)
    eff_by = np.where(
        row_has_by,
        by_arr,
        np.where(row_has_age & (age_int > 0), p_target.start.year - age_int, 0),
    )
    jan1 = (bm_arr == 1) & (bd_arr == 1)
    eff_m = np.where(bd_arr == 1, bm_arr - 1, bm_arr)
    by_mc_age = np.where(
        jan1,
        np.where(
            p_target.start.month == 12,
            (p_target.start.year + 1) - eff_by,
            p_target.start.year - eff_by,
        ),
        p_target.start.year
        - eff_by
        - np.where((bm_arr > 0) & (eff_m > p_target.start.month), 1, 0),
    )
    # 42 CFR § 406.10(a)(1) & (b)(1), 20 CFR § 404.2(c)(4): when exact birth
    # year (or annual age) and birth month are known, Medicare Part A
    # attainment governs even if monthly_age is explicitly 64 in the preceding
    # month for a 1st-of-month birthday (e.g. July 1 DOB + June monthly_age 64).
    # When birth_year and annual age are omitted, a 1st-of-month birthday in
    # the immediately following month still advances Medicare Part A attainment
    # age by 1 year (e.g. June monthly_age 64 + July 1 DOB -> 65 in June).
    has_bd_info = (eff_by > 0) & (bm_arr > 0)
    next_m = 1 if p_target.start.month == 12 else p_target.start.month + 1
    first_next_m_bday = (
        (~has_bd_info) & (mc_age > 0) & (bd_arr == 1) & (bm_arr == next_m)
    )
    mc_age_adj = np.where(first_next_m_bday, mc_age + 1.0, mc_age)
    return np.where(has_bd_info, by_mc_age.astype(np.float64), mc_age_adj)


def compute_medicaid_ltss_gross_earned_effective64(
    person, target_period, parameters, branch_name=None
):
    """Evaluate effective monthly gross earned income in exact float64,
    honoring mixed-batch reformed formulas (including defined_for, adds,
    subtracts, and abolitions) for rows without direct gross-earned input."""
    sim = getattr(person, "simulation", None)
    if branch_name is None:
        branch_name = getattr(sim, "branch_name", "default")

    def _recover_cents_local(vals):
        a32 = np.asarray(vals, dtype=np.float32)
        a64 = a32.astype(np.float64)
        r2 = np.round(a64, 2)
        h_ulp = 0.5 * np.spacing(np.abs(a32)).astype(np.float64)
        return np.where(
            (h_ulp < 0.005) & (np.abs(a64 - r2) <= h_ulp * 1.01),
            r2,
            a64,
        )

    ge_raw = np.asarray(
        person("medicaid_ltss_gross_earned_income", target_period), dtype=np.float32
    )
    ge_res = np.asarray(
        person("medicaid_ltss_gross_earned_income_precision_residual", target_period),
        dtype=np.float64,
    )
    ge_ov_on = (
        person("medicaid_ltss_gross_earned_income_override", target_period) >= 0
    ) | np.asarray(
        person("medicaid_ltss_gross_earned_income_explicit_marker", target_period),
        dtype=bool,
    )
    is_ge_reformed = sim is not None and _is_reformed_in_tbs(
        sim.tax_benefit_system,
        "medicaid_ltss_gross_earned_income",
        period_obj=target_period,
    )
    rep_e_res = (
        np.asarray(
            person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                target_period,
            ),
            dtype=np.float64,
        )
        if not is_ge_reformed
        else np.zeros(person.count, dtype=np.float64)
    )
    rep_e_used = (
        (~ge_ov_on)
        & (
            np.asarray(
                person("medicaid_ltss_reported_gross_earned_income", target_period),
                dtype=np.float32,
            )
            >= 0.0
        )
        if not is_ge_reformed
        else np.zeros(person.count, dtype=bool)
    )
    eff_ge_res = np.where(ge_ov_on, ge_res, np.where(rep_e_used, rep_e_res, 0.0))
    ge_val64 = np.where(
        eff_ge_res != 0.0,
        ge_raw.astype(np.float64) + eff_ge_res,
        _recover_cents_local(ge_raw),
    )
    if not is_ge_reformed:
        return np.maximum(ge_val64, 0.0), False

    ge_h = person.get_holder("medicaid_ltss_gross_earned_income")
    ge_direct = ge_h is not None and (
        target_period in set(ge_h.get_input_periods(branch_name=branch_name))
    )
    ge_mk = (
        np.asarray(
            person("medicaid_ltss_gross_earned_income_explicit_marker", target_period),
            dtype=bool,
        )
        if ge_direct
        else np.zeros(person.count, dtype=bool)
    )
    if not np.all(ge_mk):
        ge_v_obj = sim.tax_benefit_system.variables.get(
            "medicaid_ltss_gross_earned_income"
        )
        ge_default = (
            float(getattr(ge_v_obj, "default_value", 0.0))
            if ge_v_obj is not None
            else 0.0
        )
        ge_abolished = False
        if ge_v_obj is None or (
            getattr(ge_v_obj, "is_neutralized", False)
            or getattr(ge_v_obj, "is_deleted", False)
        ):
            ge_abolished = True
        else:
            try:
                from policyengine_core.simulations.simulation import _untraced

                ge_abolished = bool(
                    _untraced(
                        sim.tax_benefit_system.parameters(target_period)
                    ).gov.abolitions["medicaid_ltss_gross_earned_income"]
                )
            except Exception:
                ge_abolished = False
        ge_fn = None if ge_abolished else ge_v_obj.get_formula(target_period)
        ge_has_adds_subs = (not ge_abolished) and (
            getattr(ge_v_obj, "adds", None) is not None
            or getattr(ge_v_obj, "subtracts", None) is not None
        )
        if ge_direct or ge_abolished or ge_fn is not None or ge_has_adds_subs:
            ge_calc64 = np.full(person.count, ge_default, dtype=np.float64)
            if not ge_abolished:
                if ge_fn is not None:
                    import inspect

                    _n_ge = len(inspect.signature(ge_fn).parameters)
                    ge_fn_res = (
                        ge_fn(person, target_period)
                        if _n_ge == 2
                        else ge_fn(person, target_period, parameters)
                    )
                    if ge_fn_res is not None:
                        _ge_arr = np.asarray(ge_fn_res)
                        if _ge_arr.dtype == np.float32:
                            ge_calc64 = np.broadcast_to(
                                _recover_cents_local(_ge_arr),
                                (person.count,),
                            ).copy()
                        else:
                            ge_calc64 = np.broadcast_to(
                                np.asarray(_ge_arr, dtype=np.float64),
                                (person.count,),
                            ).copy()
                elif ge_has_adds_subs:
                    from policyengine_core.parameters import get_parameter

                    _ge_tot = np.zeros(person.count, dtype=np.float64)

                    def _expand_ge_terms(spec):
                        if not spec:
                            return []
                        if isinstance(spec, str):
                            if spec in sim.tax_benefit_system.variables:
                                return [spec]
                            try:
                                _pn = get_parameter(
                                    sim.tax_benefit_system.parameters, spec
                                )(target_period.start)
                                if isinstance(_pn, (list, tuple)):
                                    return list(_pn)
                                return [spec]
                            except Exception:
                                return [spec]
                        return list(spec)

                    for _sign, _items in (
                        (1.0, getattr(ge_v_obj, "adds", None)),
                        (-1.0, getattr(ge_v_obj, "subtracts", None)),
                    ):
                        for _it in _expand_ge_terms(_items):
                            if _it in sim.tax_benefit_system.variables:
                                _ge_tot = _ge_tot + _sign * _recover_cents_local(
                                    sim.calculate(_it, target_period, map_to="person")
                                )
                            else:
                                try:
                                    _pn = get_parameter(
                                        sim.tax_benefit_system.parameters, str(_it)
                                    )(target_period.start)
                                    _ge_tot = _ge_tot + _sign * float(_pn)
                                except Exception:
                                    pass
                    ge_calc64 = _ge_tot
                df_spec = getattr(ge_v_obj, "defined_for", None)
                if df_spec is not None:
                    try:
                        df_name = (
                            df_spec
                            if isinstance(df_spec, str)
                            else getattr(df_spec, "name", None)
                        )
                        if df_name is not None:
                            df_raw = sim.calculate(
                                df_name, target_period, map_to=ge_v_obj.entity.key
                            )
                            df_arr = np.asarray(df_raw)
                            df_mask = (
                                np.broadcast_to(df_arr > 0, (person.count,))
                                if df_arr.dtype.kind in "iuf"
                                else np.broadcast_to(
                                    df_arr.astype(bool), (person.count,)
                                )
                            )
                            ge_calc64 = np.where(df_mask, ge_calc64, ge_default)
                    except Exception:
                        pass
            ge_val64 = np.where(ge_mk, ge_val64, ge_calc64)
    return np.maximum(ge_val64, 0.0), True


def _is_reformed_in_tbs(tax_benefit_system, var_name, period_obj=None):
    if tax_benefit_system is None:
        return False
    from policyengine_us.system import system as _base_sys

    cv = tax_benefit_system.variables.get(var_name)
    bv = _base_sys.variables.get(var_name)
    if cv is None or bv is None:
        return True
    if getattr(cv, "is_neutralized", False) or getattr(cv, "is_deleted", False):
        return True
    if period_obj is not None:
        try:
            p_check = (
                period_obj
                if isinstance(period_obj, pe_periods.Period)
                else pe_periods.period(str(period_obj))
            )
            ab = tax_benefit_system.parameters(p_check).gov.abolitions
            if var_name in ab and bool(ab[var_name]):
                return True
        except Exception:
            p_check = None
    else:
        p_check = None
    cv_end = getattr(cv, "end", None)
    bv_end = getattr(bv, "end", None)
    if p_check is not None:
        end_changed = cv_end != bv_end and (
            cv_end is not None and str(cv_end) < str(p_check.start)
        ) != (bv_end is not None and str(bv_end) < str(p_check.start))
    else:
        end_changed = cv_end != bv_end
    if (
        end_changed
        or getattr(cv, "defined_for", None) != getattr(bv, "defined_for", None)
        or getattr(cv, "default_value", None) != getattr(bv, "default_value", None)
        or getattr(cv, "adds", None) != getattr(bv, "adds", None)
        or getattr(cv, "subtracts", None) != getattr(bv, "subtracts", None)
    ):
        return True
    if p_check is not None:
        cf = cv.get_formula(p_check)
        bf = bv.get_formula(p_check)
        if cf is not bf and (
            cf is None
            or bf is None
            or getattr(cf, "__code__", None) != getattr(bf, "__code__", None)
        ):
            return True
        return False
    cf_map = getattr(cv, "formulas", {}) or {}
    bf_map = getattr(bv, "formulas", {}) or {}
    if set(cf_map.keys()) != set(bf_map.keys()):
        return True
    for k, cf in cf_map.items():
        bf = bf_map.get(k)
        if cf is not bf and (
            cf is None
            or bf is None
            or getattr(cf, "__code__", None) != getattr(bf, "__code__", None)
        ):
            return True
    return False


_is_sparse_var_reformed = _is_reformed_in_tbs


def _read_direct_with_residual64(
    person, target_period, var_name, branch_name="default"
):
    """Read a stored direct float32 input and restore its recorded float64
    precision residual when available (avoiding cent-rounding drift above
    $131,072 on reformed paths)."""
    sim = getattr(person, "simulation", None)
    raw = person(var_name, target_period)
    arr32 = np.asarray(raw, dtype=np.float32)
    arr64 = arr32.astype(np.float64)
    res_name = PRECISION_RESIDUAL_MAP.get(var_name)
    if (
        sim is not None
        and res_name is not None
        and res_name in sim.tax_benefit_system.variables
    ):
        rh = sim.get_holder(res_name)
        if rh is not None:
            r_arr = rh.get_array(target_period, branch_name=branch_name)
            if r_arr is not None:
                return arr64 + np.asarray(r_arr, dtype=np.float32).astype(np.float64)
    rounded = np.round(arr64, 2)
    half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
    return np.where(
        (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
        rounded,
        arr64,
    )


def eval_reformed_sparse_var_core(
    person,
    target_period,
    parameters,
    var_name,
    branch_name="default",
    nonnegative=True,
):
    """Evaluate a reformed sparse-override LTSS variable with PolicyEngine Core
    parity across direct-vs-computed mixed rows, 2-arg/3-arg formulas,
    adds/subtracts (native float32 arithmetic), defined_for (evaluated before
    formula on computed rows only), end, gov.abolitions, Core carryover for
    input-only reforms, recorded direct-input precision residuals, and sibling
    sparse variable reads (including str(period), options=[], add(...),
    period.last_month, and defined_for=sibling).

    Returns ``None`` if ``var_name`` is not reformed in the active system.
    """
    sim = getattr(person, "simulation", None)
    if sim is None:
        return None
    tbs = sim.tax_benefit_system
    vr = tbs.variables.get(var_name)
    default_val = (
        float(getattr(vr, "default_value", 0.0) or 0.0) if vr is not None else 0.0
    )
    if isinstance(target_period, str):
        target_period = pe_periods.period(target_period)
    # Core checks gov.abolitions before reading cached or direct arrays.
    if is_var_abolished(parameters, target_period, var_name):
        out = np.full(person.count, default_val, dtype=np.float64)
        return np.maximum(out, 0.0) if nonnegative else out
    if not _is_reformed_in_tbs(tbs, var_name, target_period):
        return None
    if vr is None:
        return np.zeros(person.count, dtype=np.float64)

    def _recover_cents_local(values):
        arr32 = np.asarray(values, dtype=np.float32)
        arr64 = arr32.astype(np.float64)
        rounded = np.round(arr64, 2)
        half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
        return np.where(
            (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
            rounded,
            arr64,
        )

    def _eval_defined_for(def_for_name):
        if def_for_name in _SPARSE_SIBLINGS and def_for_name != var_name:
            sub_df = eval_reformed_sparse_var_core(
                person,
                target_period,
                parameters,
                def_for_name,
                branch_name=branch_name,
                nonnegative=False,
            )
            if sub_df is not None:
                return sub_df > 0
        df_raw = sim.calculate(def_for_name, target_period, map_to=vr.entity.key)
        df_arr = np.asarray(df_raw)
        return df_arr.astype(bool) if df_arr.dtype == bool else (df_arr > 0)

    def _make_sparse_proxy(ent_obj):
        class _SparseAwareEntity:
            def __init__(self, wrapped):
                self._wrapped = wrapped

            def __getattr__(self, attr):
                return getattr(self._wrapped, attr)

            def __call__(
                self, variable_name, period=None, options=None, *a_req, **kw_req
            ):
                can_intercept = (
                    period is not None
                    and not a_req
                    and not kw_req
                    and (options is None or len(options) == 0)
                )
                if (
                    can_intercept
                    and variable_name != var_name
                    and variable_name in _SPARSE_SIBLINGS
                ):
                    p_norm = (
                        pe_periods.period(period) if isinstance(period, str) else period
                    )
                    sub_res = eval_reformed_sparse_var_core(
                        self._wrapped,
                        p_norm,
                        parameters,
                        variable_name,
                        branch_name=branch_name,
                        nonnegative=False,
                    )
                    if sub_res is not None:
                        return sub_res.astype(np.float32)
                if options is None and not a_req and not kw_req:
                    return self._wrapped(variable_name, period)
                return self._wrapped(variable_name, period, options, *a_req, **kw_req)

        return _SparseAwareEntity(ent_obj)

    def _eval_adds_subtracts_f32():
        # Match Core's add/subtract arithmetic: scalar parameters accumulate as
        # Python float64 (e.g. 4096.20 - 1114.20 == 2982.00) while float32
        # variable arrays retain native float32 arithmetic before final float32 cast.
        acc = 0

        def _resolve_term(term_name):
            if term_name in tbs.variables:
                if term_name != var_name and term_name in _SPARSE_SIBLINGS:
                    sub_res = eval_reformed_sparse_var_core(
                        person,
                        target_period,
                        parameters,
                        term_name,
                        branch_name=branch_name,
                        nonnegative=False,
                    )
                    if sub_res is not None:
                        return sub_res.astype(np.float32)
                return np.asarray(
                    sim.calculate(term_name, target_period, map_to=vr.entity.key),
                    dtype=np.float32,
                )
            p_node = parameters(target_period)
            for part in str(term_name).split("."):
                p_node = getattr(p_node, part)
            return float(p_node)

        def _expand_terms(spec):
            if not spec:
                return []
            if isinstance(spec, str):
                p_node = parameters(target_period)
                for part in spec.split("."):
                    p_node = getattr(p_node, part)
                return list(p_node)
            return list(spec)

        for t_add in _expand_terms(getattr(vr, "adds", None)):
            acc = acc + _resolve_term(t_add)
        for t_sub in _expand_terms(getattr(vr, "subtracts", None)):
            acc = acc - _resolve_term(t_sub)
        return (
            np.broadcast_to(np.asarray(acc, dtype=np.float32), (person.count,))
            .astype(np.float64)
            .copy()
        )

    def _eval_input_only_carryover(holder_obj):
        out_c = np.full(person.count, default_val, dtype=np.float64)
        if holder_obj is None or not getattr(
            tbs, "auto_carry_over_input_variables", False
        ):
            return out_c
        ov_name_c = SPARSE_OVERRIDE_MAP.get(var_name)
        ov_h_c = (
            sim.get_holder(ov_name_c)
            if ov_name_c is not None and ov_name_c in tbs.variables
            else None
        )
        direct_ps_c = {
            pp
            for pp in holder_obj.get_input_periods(branch_name=branch_name)
            if pp.start < target_period.start
        }
        ov_ps_c = (
            {
                pp
                for pp in ov_h_c.get_input_periods(branch_name=branch_name)
                if pp.start < target_period.start
            }
            if ov_h_c is not None
            else set()
        )
        prior_ps = sorted(
            direct_ps_c | ov_ps_c,
            key=lambda pp: (pp.start, pp.stop),
        )
        if not prior_ps:
            return out_c
        res_name_c = PRECISION_RESIDUAL_MAP.get(var_name)
        rh_c = (
            sim.get_holder(res_name_c)
            if res_name_c is not None and res_name_c in tbs.variables
            else None
        )
        mk_name_c = f"{var_name}_explicit_marker"
        mk_h_c = sim.get_holder(mk_name_c) if mk_name_c in tbs.variables else None
        mk_ps_c = (
            set(mk_h_c.get_input_periods(branch_name=branch_name))
            if mk_h_c is not None
            else set()
        )
        upr_spec_c = getattr(vr, "uprating", None)
        u_param_c = None
        if upr_spec_c is not None:
            try:
                from policyengine_core.parameters import get_parameter

                u_param_c = get_parameter(tbs.parameters, upr_spec_c)
            except Exception:
                u_param_c = None
        for pp in prior_ps:
            if pp in direct_ps_c:
                p_arr = holder_obj.get_array(pp, branch_name=branch_name)
                is_ov_p = False
            elif ov_h_c is not None and pp in ov_ps_c:
                p_arr = ov_h_c.get_array(pp, branch_name=branch_name)
                is_ov_p = True
            else:
                continue
            if p_arr is None:
                continue
            p64 = np.asarray(p_arr, dtype=np.float32).astype(np.float64)
            if rh_c is not None:
                pr = rh_c.get_array(pp, branch_name=branch_name)
                if pr is not None:
                    p64 = p64 + np.asarray(pr, dtype=np.float32).astype(np.float64)
            if u_param_c is not None and pp.unit == target_period.unit:
                try:
                    u_src = float(u_param_c(pp.start))
                    u_tgt = float(u_param_c(target_period.start))
                    if u_src != 0.0:
                        p64 = p64 * (u_tgt / u_src)
                except Exception:
                    pass
            if pp in mk_ps_c:
                pm = mk_h_c.get_array(pp, branch_name=branch_name)
                row_m = (
                    np.asarray(pm, dtype=bool)
                    if pm is not None
                    else np.ones(person.count, dtype=bool)
                )
            elif is_ov_p:
                row_m = np.asarray(p_arr, dtype=np.float32) >= 0.0
            else:
                row_m = np.ones(person.count, dtype=bool)
            out_c = np.where(row_m, p64, out_c)
        return out_c

    h = person.get_holder(var_name)
    direct_in = h is not None and (
        target_period in set(h.get_input_periods(branch_name=branch_name))
    )
    mk_name = f"{var_name}_explicit_marker"
    if direct_in and mk_name in tbs.variables:
        mk_arr = np.asarray(person(mk_name, target_period), dtype=bool)
    else:
        mk_arr = np.zeros(person.count, dtype=bool)

    vr_end = getattr(vr, "end", None)
    past_end = vr_end is not None and str(vr_end) < str(target_period.start)

    if direct_in and np.any(mk_arr) and not np.all(mk_arr):
        dir_vals = _read_direct_with_residual64(
            person, target_period, var_name, branch_name=branch_name
        )
        if getattr(vr, "is_neutralized", False) or getattr(vr, "is_deleted", False):
            fn_vals = np.full(person.count, default_val, dtype=np.float64)
        else:
            def_for = getattr(vr, "defined_for", None)
            df_mask = _eval_defined_for(def_for) if def_for is not None else None
            # Only invoke formula/adds/subtracts if at least one COMPUTED
            # (non-direct) row satisfies defined_for.
            if df_mask is not None and not np.any(df_mask & (~mk_arr)):
                fn_vals = np.full(person.count, default_val, dtype=np.float64)
            else:
                vfn = vr.get_formula(target_period)
                has_adds_subs = bool(
                    getattr(vr, "adds", None) or getattr(vr, "subtracts", None)
                )
                if vfn is not None and not past_end:
                    proxy_ent = _make_sparse_proxy(person)
                    n_params = len(inspect.signature(vfn).parameters)
                    raw_v = (
                        vfn(proxy_ent, target_period)
                        if n_params == 2
                        else vfn(proxy_ent, target_period, parameters)
                    )
                    fn_vals = np.broadcast_to(
                        np.asarray(raw_v, dtype=np.float64), (person.count,)
                    ).copy()
                    if df_mask is not None:
                        fn_vals = np.where(df_mask, fn_vals, default_val)
                    fn_vals = _recover_cents_local(fn_vals)
                elif has_adds_subs:
                    fn_vals = _eval_adds_subtracts_f32()
                    if df_mask is not None:
                        fn_vals = np.where(df_mask, fn_vals, default_val)
                else:
                    fn_vals = _eval_input_only_carryover(h)
                    if df_mask is not None:
                        fn_vals = np.where(df_mask, fn_vals, default_val)
        out = np.where(mk_arr, dir_vals, fn_vals)
    else:
        sib_mixed = False
        if not direct_in:
            for sib_name in _SPARSE_SIBLINGS:
                if sib_name == var_name:
                    continue
                sh = person.get_holder(sib_name)
                smk_name = f"{sib_name}_explicit_marker"
                smk_h = (
                    person.get_holder(smk_name) if smk_name in tbs.variables else None
                )
                if sh is not None and smk_h is not None:
                    smk_ps = set(smk_h.get_input_periods(branch_name=branch_name))
                    for sp_s in sh.get_input_periods(branch_name=branch_name):
                        if sp_s in smk_ps and _is_reformed_in_tbs(tbs, sib_name, sp_s):
                            sm_a = smk_h.get_array(sp_s, branch_name=branch_name)
                            if sm_a is not None:
                                sm_b = np.asarray(sm_a, dtype=bool)
                                if np.any(sm_b) and not np.all(sm_b):
                                    sib_mixed = True
                                    break
                if sib_mixed:
                    break
        if sib_mixed:
            if getattr(vr, "is_neutralized", False) or getattr(vr, "is_deleted", False):
                out = np.full(person.count, default_val, dtype=np.float64)
            else:
                def_for = getattr(vr, "defined_for", None)
                df_mask = _eval_defined_for(def_for) if def_for is not None else None
                if df_mask is not None and not np.any(df_mask):
                    out = np.full(person.count, default_val, dtype=np.float64)
                else:
                    vfn = vr.get_formula(target_period)
                    has_adds_subs = bool(
                        getattr(vr, "adds", None) or getattr(vr, "subtracts", None)
                    )
                    if vfn is not None and not past_end:
                        proxy_ent = _make_sparse_proxy(person)
                        n_params = len(inspect.signature(vfn).parameters)
                        raw_v = (
                            vfn(proxy_ent, target_period)
                            if n_params == 2
                            else vfn(proxy_ent, target_period, parameters)
                        )
                        out = np.broadcast_to(
                            np.asarray(raw_v, dtype=np.float64), (person.count,)
                        ).copy()
                        if df_mask is not None:
                            out = np.where(df_mask, out, default_val)
                        out = _recover_cents_local(out)
                    elif has_adds_subs:
                        out = _eval_adds_subtracts_f32()
                        if df_mask is not None:
                            out = np.where(df_mask, out, default_val)
                    else:
                        out = _eval_input_only_carryover(h)
                        if df_mask is not None:
                            out = np.where(df_mask, out, default_val)
        elif direct_in:
            out = _read_direct_with_residual64(
                person, target_period, var_name, branch_name=branch_name
            )
        else:
            has_formula_or_decl = (
                vr.get_formula(target_period) is not None and not past_end
            ) or bool(getattr(vr, "adds", None) or getattr(vr, "subtracts", None))
            _ov_nm_check = SPARSE_OVERRIDE_MAP.get(var_name)
            _ov_h_check = (
                sim.get_holder(_ov_nm_check)
                if _ov_nm_check is not None and _ov_nm_check in tbs.variables
                else None
            )
            _has_prior_direct_or_ov = (
                h is not None
                and any(
                    pp.start < target_period.start
                    for pp in h.get_input_periods(branch_name=branch_name)
                )
            ) or (
                _ov_h_check is not None
                and any(
                    pp.start < target_period.start
                    for pp in _ov_h_check.get_input_periods(branch_name=branch_name)
                )
            )
            if (
                not has_formula_or_decl
                and not getattr(vr, "is_neutralized", False)
                and not getattr(vr, "is_deleted", False)
                and h is not None
                and _has_prior_direct_or_ov
            ):
                def_for = getattr(vr, "defined_for", None)
                df_mask = _eval_defined_for(def_for) if def_for is not None else None
                out = _eval_input_only_carryover(h)
                if df_mask is not None:
                    out = np.where(df_mask, out, default_val)
            else:
                raw_native = person(var_name, target_period)
                if getattr(vr, "adds", None) or getattr(vr, "subtracts", None):
                    out = np.asarray(raw_native, dtype=np.float32).astype(np.float64)
                else:
                    out = _recover_cents_local(raw_native)
    return np.maximum(out, 0.0) if nonnegative else out


def preprocess_ltss_mn_situation(
    situation, default_period=None, tax_benefit_system=None
):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit per-person sparse LTSS inputs and axes into *_override
       for each period where the target variable is unreformed so Core does not
       skip the derived formula for non-overridden rows in mixed-person batches.
    2. Compute float64-minus-float32 precision residuals for currency inputs so
       cent-exact thresholds above $131,072 are preserved automatically.
    3. Record per-person explicit markers for cost_of_care, student attendance,
       monthly_age, age, resources, CSRA, state/local aid, initial determination,
       and countable income (including axes) to guarantee row isolation.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation

    _REDIRECT_MAP = SPARSE_OVERRIDE_MAP

    def _is_reformed_at(var_name, p_raw):
        p_use = p_raw if p_raw is not None else default_period
        return _is_reformed_in_tbs(tax_benefit_system, var_name, period_obj=p_use)

    def _can_redirect_at(var_name, p_raw):
        if _is_reformed_at(var_name, p_raw):
            return False
        if var_name == CSRA_VAR:
            p_use = p_raw if p_raw is not None else default_period
            if p_use is not None:
                try:
                    p_obj = pe_periods.period(p_use)
                    if str(p_obj.start) < "2026-01-01":
                        return False
                except Exception:
                    if str(p_use)[:4].isdigit() and int(str(p_use)[:4]) < 2026:
                        return False
        return True

    axes = situation.get("axes")
    people_keys = list(people.keys())
    has_redirect_axis = False
    axis_periods_by_person = {
        pk: {v_k: set() for v_k in _ALL_MARKER_MAP} for pk in people_keys
    }
    has_any_axis_marker = False
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if isinstance(ax, dict):
                    ax_name = ax.get("name")
                    ax_p = ax.get("period", default_period)
                    if ax_name in _REDIRECT_MAP and _can_redirect_at(ax_name, ax_p):
                        has_redirect_axis = True
                    if ax_name in _ALL_MARKER_MAP and ax_p is not None:
                        ax_idx = ax.get("index", 0)
                        target_keys = []
                        if (
                            isinstance(ax_idx, numbers.Integral)
                            and not isinstance(ax_idx, bool)
                            and 0 <= int(ax_idx) < len(people_keys)
                        ):
                            target_keys = [people_keys[int(ax_idx)]]
                        elif (
                            isinstance(ax_idx, str) and ax_idx in axis_periods_by_person
                        ):
                            target_keys = [ax_idx]
                        elif ax_idx is None and people_keys:
                            target_keys = [people_keys[0]]
                        for tk in target_keys:
                            axis_periods_by_person[tk][ax_name].add(str(ax_p))
                            has_any_axis_marker = True
    needs_copy = bool(has_any_axis_marker or has_redirect_axis)
    for p_data in people.values():
        if not isinstance(p_data, dict):
            continue
        if (
            any(k in p_data for k in _REDIRECT_MAP)
            or any(k in p_data for k in _ALL_MARKER_MAP)
            or any(k in p_data for k in PRECISION_RESIDUAL_MAP)
        ):
            needs_copy = True
            break
    if not needs_copy:
        return situation
    out = deepcopy(situation)
    out["people"] = {k: deepcopy(v) for k, v in people.items()}
    if has_redirect_axis:
        out_axes = out.get("axes")
        if isinstance(out_axes, list):
            for dim in out_axes:
                if not isinstance(dim, list):
                    continue
                for ax in dim:
                    if not isinstance(ax, dict):
                        continue
                    ax_n = ax.get("name")
                    if ax_n in _REDIRECT_MAP and _can_redirect_at(
                        ax_n, ax.get("period", default_period)
                    ):
                        ax["name"] = _REDIRECT_MAP[ax_n]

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
                    if var_key in _YEAR_MARKER_VARS
                    else str(default_period)
                )
                m_dict[dp_key] = True
                p_data[marker_key] = m_dict
            else:
                p_data[marker_key] = True

    for p_key, p_data in out["people"].items():
        if not isinstance(p_data, dict):
            continue
        p_ax = axis_periods_by_person.get(p_key, {})
        for v_k, m_k in _ALL_MARKER_MAP.items():
            _mark_periods(p_data, v_k, m_k, p_ax.get(v_k, set()))
        for var_name, res_name in PRECISION_RESIDUAL_MAP.items():
            if var_name not in p_data:
                continue
            raw_val = p_data[var_name]
            if raw_val is None:
                continue
            if isinstance(raw_val, dict):
                res_dict = (
                    dict(p_data.get(res_name, {}))
                    if isinstance(p_data.get(res_name), dict)
                    else {}
                )
                for k, v in raw_val.items():
                    if v is None:
                        continue
                    r = _scalar_residual(v)
                    if r != 0.0 or k not in res_dict:
                        res_dict[k] = r
                if res_dict:
                    p_data[res_name] = res_dict
            else:
                r = _scalar_residual(raw_val)
                if r != 0.0 or res_name not in p_data:
                    p_data[res_name] = r
        for src_var, ov_var in _REDIRECT_MAP.items():
            if src_var not in p_data:
                continue
            raw_val = p_data[src_var]
            src_res = PRECISION_RESIDUAL_MAP.get(src_var)
            ov_res = PRECISION_RESIDUAL_MAP.get(ov_var)
            if isinstance(raw_val, dict):
                keep_direct = {}
                move_ov = (
                    dict(p_data[ov_var]) if isinstance(p_data.get(ov_var), dict) else {}
                )
                ov_res_dict = (
                    dict(p_data[ov_res])
                    if (ov_res and isinstance(p_data.get(ov_res), dict))
                    else {}
                )
                moved_any = False
                for p_k, v_k in raw_val.items():
                    if _can_redirect_at(src_var, p_k):
                        if p_k not in move_ov:
                            move_ov[p_k] = v_k
                            if ov_res and ov_res != src_res and v_k is not None:
                                r_k = _scalar_residual(v_k)
                                if r_k != 0.0 or p_k not in ov_res_dict:
                                    ov_res_dict[p_k] = r_k
                        moved_any = True
                    else:
                        keep_direct[p_k] = v_k
                if moved_any:
                    if keep_direct:
                        p_data[src_var] = keep_direct
                    else:
                        p_data.pop(src_var, None)
                    p_data[ov_var] = move_ov
                    if ov_res and ov_res != src_res and ov_res_dict:
                        p_data[ov_res] = ov_res_dict
            elif _can_redirect_at(src_var, default_period):
                p_data.pop(src_var, None)
                if ov_var not in p_data:
                    p_data[ov_var] = raw_val
                    if ov_res and ov_res != src_res and raw_val is not None:
                        r_s = _scalar_residual(raw_val)
                        if r_s != 0.0 or ov_res not in p_data:
                            p_data[ov_res] = r_s
    return out


def install_ltss_mn_input_hooks():
    """Capture float64-minus-float32 precision residuals on post-build set_input calls."""
    build_from_entities = SimulationBuilder.build_from_entities
    if not getattr(build_from_entities, "_tracks_ltss_mn_builder_load", False):

        @wraps(build_from_entities)
        def wrapped_build_from_entities(self, *args, **kwargs):
            token = _IN_BUILDER_LOAD.set(True)
            try:
                sim_res = build_from_entities(self, *args, **kwargs)
            finally:
                _IN_BUILDER_LOAD.reset(token)
            try:
                ent_dict = (
                    args[1]
                    if len(args) >= 2
                    else (kwargs.get("input_dict") or kwargs.get("entities"))
                )
                if isinstance(ent_dict, dict):
                    sim_res._ltss_builder_input = ent_dict
                    p_ent = ent_dict.get("people") or ent_dict.get("persons")
                    if isinstance(p_ent, dict):
                        sim_res._ltss_builder_people_order = tuple(p_ent.keys())
                        ssdi_map = {
                            pid: dict(pdata["social_security_disability"])
                            for pid, pdata in p_ent.items()
                            if isinstance(pdata, dict)
                            and isinstance(
                                pdata.get("social_security_disability"), dict
                            )
                        }
                        if ssdi_map:
                            sim_res._ltss_builder_ssdi_input = ssdi_map
                        ssdi_rep_map = {
                            pid: dict(pdata["social_security_disability_reported"])
                            for pid, pdata in p_ent.items()
                            if isinstance(pdata, dict)
                            and isinstance(
                                pdata.get("social_security_disability_reported"), dict
                            )
                        }
                        if ssdi_rep_map:
                            sim_res._ltss_builder_ssdi_reported_input = ssdi_rep_map
                        ma_map = {
                            pid: (
                                dict(pdata["monthly_age"])
                                if isinstance(pdata.get("monthly_age"), dict)
                                else pdata["monthly_age"]
                            )
                            for pid, pdata in p_ent.items()
                            if isinstance(pdata, dict)
                            and pdata.get("monthly_age") is not None
                        }
                        if ma_map:
                            sim_res._ltss_builder_monthly_age_input = ma_map
                        ind_res_map = {
                            pid: (
                                dict(
                                    pdata[
                                        "medicaid_ltss_individual_countable_resources"
                                    ]
                                )
                                if isinstance(
                                    pdata.get(
                                        "medicaid_ltss_individual_countable_resources"
                                    ),
                                    dict,
                                )
                                else pdata[
                                    "medicaid_ltss_individual_countable_resources"
                                ]
                            )
                            for pid, pdata in p_ent.items()
                            if isinstance(pdata, dict)
                            and pdata.get(
                                "medicaid_ltss_individual_countable_resources"
                            )
                            is not None
                        }
                        if ind_res_map:
                            sim_res._ltss_builder_ind_res_input = ind_res_map
            except Exception:
                pass
            return sim_res

        wrapped_build_from_entities._tracks_ltss_mn_builder_load = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    expand_axes = SimulationBuilder.expand_axes
    if not getattr(expand_axes, "_captures_ltss_mn_axis_precision", False):

        @wraps(expand_axes)
        def wrapped_expand_axes(self, *args, **kwargs):
            result = expand_axes(self, *args, **kwargs)
            axes_list = getattr(self, "axes", None)
            if not axes_list:
                return result
            has_prec_axis = any(
                isinstance(ax, dict) and ax.get("name") in PRECISION_RESIDUAL_MAP
                for parallel_axes in axes_list
                if parallel_axes
                for ax in parallel_axes
            )
            if not has_prec_axis:
                return result
            axes_counts = [
                parallel_axes[0]["count"]
                for parallel_axes in axes_list
                if parallel_axes
            ]
            if not axes_counts:
                return result
            cell_count = int(np.prod(axes_counts))

            def _apply_axis_precision(
                ax_name, res_name, ax_idx, ax_p, step, vals64, total_cells
            ):
                if res_name is None or res_name not in self.variable_entities:
                    return
                src_arr = self.get_input(ax_name, ax_p)
                if src_arr is not None and src_arr.size >= total_cells * step:
                    stored64 = np.asarray(
                        src_arr[ax_idx::step], dtype=np.float32
                    ).astype(np.float64)
                else:
                    stored64 = vals64.astype(np.float32).astype(np.float64)
                res_vals = (vals64 - stored64).astype(np.float32)
                res_arr = self.get_input(res_name, ax_p)
                if res_arr is None:
                    res_arr = np.zeros(total_cells * step, dtype=np.float32)
                else:
                    res_arr = np.array(res_arr, dtype=np.float32, copy=True)
                    if res_arr.size == step and total_cells > 1:
                        res_arr = np.tile(res_arr, total_cells)
                    elif res_arr.size == 1 and total_cells * step > 1:
                        res_arr = np.full(
                            total_cells * step,
                            float(res_arr.flat[0]),
                            dtype=np.float32,
                        )
                res_arr[ax_idx::step] = res_vals
                self.input_buffer.setdefault(res_name, {})[ax_p] = res_arr

            if len(axes_list) == 1:
                parallel_axes = axes_list[0]
                axis_count = parallel_axes[0]["count"]
                for axis in parallel_axes:
                    ax_name = axis.get("name")
                    res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                    if res_name is None:
                        continue
                    ax_entity = self.get_variable_entity(ax_name)
                    step = self.entity_counts[ax_entity.plural]
                    ax_idx = int(axis.get("index", 0))
                    ax_p = str(
                        pe_periods.period(axis.get("period") or self.default_period)
                    )
                    if axis_count == 1:
                        vals64 = np.array([float(axis["min"])], dtype=np.float64)
                    else:
                        vals64 = np.linspace(
                            float(axis["min"]),
                            float(axis["max"]),
                            int(axis_count),
                            dtype=np.float64,
                        )
                    _apply_axis_precision(
                        ax_name, res_name, ax_idx, ax_p, step, vals64, cell_count
                    )
            else:
                grids = np.meshgrid(
                    *[np.arange(c, dtype=np.intp) for c in axes_counts],
                    indexing="xy",
                )
                for dim_idx, parallel_axes in enumerate(axes_list):
                    if not parallel_axes:
                        continue
                    axis_count = parallel_axes[0]["count"]
                    dim_flat = grids[dim_idx].ravel()
                    for axis in parallel_axes:
                        ax_name = axis.get("name")
                        res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                        if res_name is None:
                            continue
                        ax_entity = self.get_variable_entity(ax_name)
                        step = self.entity_counts[ax_entity.plural]
                        ax_idx = int(axis.get("index", 0))
                        ax_p = str(
                            pe_periods.period(axis.get("period") or self.default_period)
                        )
                        if axis_count == 1:
                            base_vals = np.array([float(axis["min"])], dtype=np.float64)
                        else:
                            base_vals = np.linspace(
                                float(axis["min"]),
                                float(axis["max"]),
                                int(axis_count),
                                dtype=np.float64,
                            )
                        vals64 = base_vals[dim_flat]
                        _apply_axis_precision(
                            ax_name, res_name, ax_idx, ax_p, step, vals64, cell_count
                        )
            return result

        wrapped_expand_axes._captures_ltss_mn_axis_precision = True
        SimulationBuilder.expand_axes = wrapped_expand_axes

    set_input = Holder.set_input
    if getattr(set_input, "_captures_ltss_mn_precision", False):
        return

    def _note_ltss_derived_write(holder):
        sim = getattr(holder, "simulation", None)
        if sim is None:
            return
        sim._ltss_derived_cache_epoch = getattr(sim, "_ltss_derived_cache_epoch", 0) + 1

    orig_holder_set = getattr(Holder, "_set", None)
    if orig_holder_set is not None:
        if not getattr(orig_holder_set, "_tracks_ltss_derived_cache", False):

            @wraps(orig_holder_set)
            def holder_set_tracking_ltss(holder, *args, **kwargs):
                derived = kwargs.get("derived", args[4] if len(args) > 4 else False)
                if derived:
                    _note_ltss_derived_write(holder)
                return orig_holder_set(holder, *args, **kwargs)

            holder_set_tracking_ltss._tracks_ltss_derived_cache = True
            Holder._set = holder_set_tracking_ltss
    else:
        orig_put_in_cache = Holder.put_in_cache
        if not getattr(orig_put_in_cache, "_tracks_ltss_derived_cache", False):

            @wraps(orig_put_in_cache)
            def put_in_cache_tracking_ltss(
                holder, value, period, branch_name="default", derived=False
            ):
                if derived:
                    _note_ltss_derived_write(holder)
                return orig_put_in_cache(
                    holder, value, period, branch_name=branch_name, derived=derived
                )

            put_in_cache_tracking_ltss._tracks_ltss_derived_cache = True
            Holder.put_in_cache = put_in_cache_tracking_ltss

    def _needs_ltss_invalidation(sim, branch_name="default"):
        if getattr(sim, "_calculations_in_flight", 0) > 0:
            return False
        epoch = getattr(sim, "_ltss_derived_cache_epoch", 0)
        if epoch == 0:
            return False
        return getattr(sim, "_ltss_last_invalidated_epoch", -1) != epoch

    def _invalidate_ltss_downstream(
        sim,
        raw_delete_arrays,
        raw_set_input,
        exclude_var,
        period=None,
        branch_name="default",
    ):
        for cur_sim in (sim,):
            cur_epoch = getattr(cur_sim, "_ltss_derived_cache_epoch", 0)
            if cur_epoch == 0:
                continue
            if getattr(cur_sim, "_ltss_last_invalidated_epoch", -1) == cur_epoch:
                continue
            drop_fn = getattr(cur_sim, "_drop_computed", None)
            if callable(drop_fn):
                drop_fn(None)
            else:
                cur_bn = getattr(cur_sim, "branch_name", branch_name)
                for pop in getattr(cur_sim, "populations", {}).values():
                    holders = getattr(pop, "_holders", None)
                    if not isinstance(holders, dict):
                        continue
                    for v_name, dep_h in list(holders.items()):
                        if (
                            v_name == exclude_var
                            or v_name.endswith("_explicit_marker")
                            or v_name.endswith("_explicit_input_marker")
                        ):
                            continue
                        vis_inputs = set(dep_h.get_input_periods(branch_name=cur_bn))
                        for kp in list(dep_h.get_known_periods(branch_name=cur_bn)):
                            if kp not in vis_inputs:
                                raw_delete_arrays(dep_h, kp, branch_name=cur_bn)
                fc = getattr(cur_sim, "_fast_cache", None)
                if isinstance(fc, dict):
                    fc.clear()
            cur_sim._ltss_last_invalidated_epoch = cur_epoch

    raw_delete_arrays_orig = Holder.delete_arrays

    @wraps(set_input)
    def set_input_with_ltss_precision(holder, period, array, branch_name="default"):
        var_name = holder.variable.name
        res_name = PRECISION_RESIDUAL_MAP.get(var_name)
        ov_name = SPARSE_OVERRIDE_MAP.get(var_name)
        m_var = _ALL_MARKER_MAP.get(var_name)
        in_builder = _IN_BUILDER_LOAD.get()
        sim = getattr(holder, "simulation", None)
        ltss_active = (
            sim is not None
            and not in_builder
            and not _IN_INVALIDATION.get()
            and not holder.variable.is_neutralized
            and not var_name.endswith("_precision_residual")
            and not var_name.endswith("_explicit_marker")
            and not var_name.endswith("_explicit_input_marker")
            and _needs_ltss_invalidation(sim, branch_name=branch_name)
        )
        if (
            res_name is None
            and ov_name is None
            and m_var is None
            and not ltss_active
            and not (
                sim is not None
                and not in_builder
                and not _IN_INVALIDATION.get()
                and getattr(sim, "parent_branch", None) is not None
                and np.ndim(array) == 0
            )
        ):
            return set_input(holder, period, array, branch_name)
        is_noop_write = False
        p_norm = None
        norm_scalar_arr = None
        prev_arr = None
        if ltss_active or (
            sim is not None
            and not in_builder
            and not _IN_INVALIDATION.get()
            and getattr(sim, "parent_branch", None) is not None
            and np.ndim(array) == 0
        ):
            try:
                p_norm = (
                    period
                    if isinstance(period, pe_periods.Period)
                    else pe_periods.period(period)
                )
                if p_norm in holder.get_input_periods(branch_name=branch_name):
                    prev_arr = holder.get_array(p_norm, branch_name=branch_name)
                    if prev_arr is not None:
                        prev_np = np.asarray(prev_arr)
                        new_np = np.asarray(array)
                        was_scalar = (
                            new_np.ndim == 0 and prev_np.ndim > 0 and prev_np.size == 1
                        )
                        if was_scalar:
                            new_np = np.broadcast_to(new_np, prev_np.shape)
                        if prev_np.shape == new_np.shape:
                            if np.issubdtype(prev_np.dtype, np.floating):
                                new_cast = new_np.astype(prev_np.dtype, copy=False)
                                is_noop_write = bool(
                                    np.array_equal(prev_np, new_cast, equal_nan=True)
                                )
                                if is_noop_write and was_scalar:
                                    norm_scalar_arr = np.array(
                                        new_cast, dtype=prev_np.dtype, copy=True
                                    )
                            else:
                                is_noop_write = bool(np.array_equal(prev_np, new_np))
                                if is_noop_write and was_scalar:
                                    norm_scalar_arr = np.array(
                                        new_np, dtype=prev_np.dtype, copy=True
                                    )
            except Exception:
                is_noop_write = False
                norm_scalar_arr = None
        residual = None
        if (
            res_name is not None
            and not in_builder
            and not holder.variable.is_neutralized
        ):
            try:
                arr64 = _to_float64_array(array)
                arr32_64 = arr64.astype(np.float32).astype(np.float64)
                diff = arr64 - arr32_64
                diff = np.where(np.isfinite(diff), diff, 0.0)
                residual = diff.astype(np.float32)
                if residual.ndim == 0 or (
                    residual.size == 1
                    and (
                        (norm_scalar_arr is not None and norm_scalar_arr.size > 1)
                        or (prev_arr is not None and np.asarray(prev_arr).size > 1)
                    )
                ):
                    if norm_scalar_arr is not None:
                        residual = np.full(
                            norm_scalar_arr.shape,
                            float(residual.item()),
                            dtype=np.float32,
                        )
                    elif prev_arr is not None:
                        residual = np.full(
                            np.asarray(prev_arr).shape,
                            float(residual.item()),
                            dtype=np.float32,
                        )
            except (TypeError, ValueError, OverflowError, SyntaxError):
                residual = None
            res_already_same = False
            if is_noop_write and residual is not None and sim is not None:
                try:
                    if res_name in sim.tax_benefit_system.variables:
                        rh = sim.get_holder(res_name)
                        prev_r = rh.get_array(
                            p_norm if p_norm is not None else period,
                            branch_name=branch_name,
                        )
                        if prev_r is not None and np.array_equal(
                            np.asarray(prev_r),
                            np.broadcast_to(residual, np.asarray(prev_r).shape),
                            equal_nan=True,
                        ):
                            res_already_same = True
                        elif prev_r is None and np.all(residual == 0.0):
                            res_already_same = True
                        else:
                            is_noop_write = False
                except Exception:
                    is_noop_write = False
        # Batch 13 R9 P1 #1: Setting a January monthly override on annual
        # social_security_disability when a calendar-year input already exists
        # collides with Core's rolling-year storage slot ("year:YYYY-01:1" ==
        # "YYYY") and raises ValueError: Inconsistent input. Preserve the
        # existing annual input and record the January override directly in
        # _ltss_ssdi_exact_inputs without touching Core's colliding annual slot.
        _p_jan_ssdi = (
            p_norm
            if p_norm is not None
            else (
                pe_periods.period(period)
                if var_name == "social_security_disability"
                else None
            )
        )
        _p_mo_ssdi = (
            p_norm
            if p_norm is not None
            else (
                pe_periods.period(period)
                if var_name == "social_security_disability"
                else None
            )
        )
        # Batch 13 R10 P1-01/P1-02/P1-03: intercept ALL post-build single-month
        # writes to social_security_disability (both January and non-January) so
        # they never overwrite Core's annual slot, leak into February/other
        # months, or collide with genuine rolling-year inputs. Always invalidate
        # downstream LTSS holders on BOTH root and child simulations.
        if (
            var_name == "social_security_disability"
            and not in_builder
            and not holder.variable.is_neutralized
            and _p_mo_ssdi is not None
            and _p_mo_ssdi.unit == pe_periods.MONTH
            and _p_mo_ssdi.size == 1
            and sim is not None
        ):
            try:
                from policyengine_us.tools.social_security_inputs import (
                    _initial_social_security_ingress,
                )

                _is_init_mo = bool(_initial_social_security_ingress.get())
            except Exception:
                _is_init_mo = False
            if not _is_init_mo and not _IN_BUILDER_LOAD.get():
                # Batch 13 R11 P1 #5: enforce Core read-only, shape/dtype, and
                # NaN input safeguards before storing a runtime monthly override.
                try:
                    from policyengine_core.simulations.simulation import (
                        refuse_on_read_only as _core_refuse_ro,
                    )

                    _core_refuse_ro(sim, "set_input")
                except ImportError:
                    if getattr(sim, "read_only", False) or getattr(
                        sim, "_read_only", False
                    ):
                        raise RuntimeError(
                            "Simulation is read-only; set_input is refused."
                        )
                if _is_reformed_in_tbs(
                    getattr(sim, "tax_benefit_system", None),
                    "social_security_disability",
                    _p_mo_ssdi,
                ):
                    # When SSDI is replaced by a reform (e.g. a monthly or
                    # constant annual formula), do not store an ignored sidecar
                    # override (which would pollute export_source_inputs) or
                    # overwrite the replacement formula with a raw monthly input.
                    return None
                if holder.variable.value_type in (float, int) and isinstance(
                    array, str
                ):
                    from policyengine_core import tools as _pe_tools

                    array = _pe_tools.eval_expression(array)
                # Batch 13 R13 P1 #2: perform the normal Core Holder write so
                # public Holder.get_input_periods() / get_array("year:2026-10")
                # preserve exact Core visibility outside LTSS, while recording
                # the exact monthly override + physical slot for LTSS scoping.
                # If the physical YEAR slot is already occupied by a genuine
                # annual/rolling input (e.g., year:2026 before a 2026-01
                # monthly override), keep the annual Holder input intact and
                # still validate via holder._to_array(..., validate_nan=True).
                _p_store_mo = _p_mo_ssdi.start.period(pe_periods.YEAR)
                _pre_in_ps_mo = set(holder.get_input_periods(branch_name=branch_name))
                _existing_store_mo = _p_store_mo in _pre_in_ps_mo
                if not _existing_store_mo:
                    try:
                        from policyengine_core.holders.helpers import (
                            get_stored_input as _get_stored_in_mo,
                        )

                        _existing_store_mo = (
                            _get_stored_in_mo(holder, _p_store_mo, branch_name)
                            is not None
                        )
                    except Exception:
                        _existing_store_mo = (
                            holder.get_array(_p_store_mo, branch_name=branch_name)
                            is not None
                        )
                _mo_slots = getattr(sim, "_ltss_ssdi_monthly_phys_slots", None)
                if not isinstance(_mo_slots, set):
                    _mo_slots = set()
                    sim._ltss_ssdi_monthly_phys_slots = _mo_slots
                _val_mo_arg = norm_scalar_arr if norm_scalar_arr is not None else array
                result_mo = None
                if _existing_store_mo and (branch_name, _p_store_mo) not in _mo_slots:
                    _arr_chk_mo = (
                        _val_mo_arg
                        if isinstance(_val_mo_arg, np.ndarray)
                        else np.array(_val_mo_arg)
                    )
                    holder._to_array(_arr_chk_mo, validate_nan=True)
                else:
                    # Batch 13 R14 P1 #2: validate the replacement array BEFORE
                    # deleting any existing physical slot (and restore the old
                    # physical slot if set_input still raises) so a rejected
                    # write (e.g. NaN) never erases the last valid public input.
                    _arr_chk_mo = (
                        _val_mo_arg
                        if isinstance(_val_mo_arg, np.ndarray)
                        else np.array(_val_mo_arg)
                    )
                    holder._to_array(_arr_chk_mo, validate_nan=True)
                    _prev_stored_mo = None
                    if _existing_store_mo and (branch_name, _p_store_mo) in _mo_slots:
                        try:
                            from policyengine_core.holders.helpers import (
                                get_stored_input as _get_stored_in_mo2,
                            )

                            _prev_stored_mo = _get_stored_in_mo2(
                                holder, _p_store_mo, branch_name
                            )
                        except Exception:
                            _prev_stored_mo = holder.get_array(
                                _p_store_mo, branch_name=branch_name
                            )
                        if _prev_stored_mo is not None:
                            _prev_stored_mo = np.array(_prev_stored_mo, copy=True)
                        raw_delete_arrays_orig(holder, _p_store_mo, branch_name)
                    try:
                        result_mo = set_input(
                            holder,
                            period,
                            _val_mo_arg,
                            branch_name,
                        )
                    except Exception:
                        if _prev_stored_mo is not None:
                            try:
                                set_input(
                                    holder,
                                    _p_store_mo,
                                    _prev_stored_mo,
                                    branch_name,
                                )
                            except Exception:
                                pass
                        raise
                    _post_in_ps_mo = set(
                        holder.get_input_periods(branch_name=branch_name)
                    )
                    _added_phys_mo = _post_in_ps_mo - _pre_in_ps_mo
                    if _added_phys_mo:
                        for _ap_mo in _added_phys_mo:
                            _mo_slots.add((branch_name, _ap_mo))
                    else:
                        _mo_slots.add((branch_name, _p_store_mo))
                _arr64_mo = _to_float64_array(array)
                if _arr64_mo is not None:
                    _n_mo = holder.population.count
                    _arr64_mo = np.broadcast_to(_arr64_mo, (_n_mo,)).copy()
                    _ssdi_rec_mo = getattr(sim, "_ltss_ssdi_exact_inputs", None)
                    if not isinstance(_ssdi_rec_mo, dict):
                        _ssdi_rec_mo = {}
                        sim._ltss_ssdi_exact_inputs = _ssdi_rec_mo
                    _ssdi_rec_mo[(branch_name, _p_mo_ssdi)] = _arr64_mo
                    _ssdi_del_mo = getattr(sim, "_ltss_ssdi_deleted_periods", None)
                    if isinstance(_ssdi_del_mo, set):
                        _ssdi_del_mo.discard((branch_name, _p_mo_ssdi))
                    _ss_set_mo = getattr(sim, "_ltss_ss_set_inputs", None)
                    if not isinstance(_ss_set_mo, set):
                        _ss_set_mo = set()
                        sim._ltss_ss_set_inputs = _ss_set_mo
                    _ss_set_mo.add((branch_name, var_name, _p_mo_ssdi))
                    if _needs_ltss_invalidation(sim, branch_name=branch_name):
                        _tok_ss_i = _IN_INVALIDATION.set(True)
                        try:
                            _invalidate_ltss_downstream(
                                sim,
                                raw_delete_arrays_orig,
                                set_input,
                                exclude_var=var_name,
                                period=None,
                                branch_name=branch_name,
                            )
                        finally:
                            _IN_INVALIDATION.reset(_tok_ss_i)
                    _fc_mo = getattr(sim, "_fast_cache", None)
                    if isinstance(_fc_mo, dict):
                        _fc_mo.clear()
                return result_mo
        result = set_input(
            holder,
            period,
            norm_scalar_arr if norm_scalar_arr is not None else array,
            branch_name,
        )
        # Record runtime post-build set_input periods on the holder itself so
        # variables like `is_child_of_tax_head` and `monthly_age` distinguish
        # runtime whole-vector writes from sparse constructor inputs (Batch 13 R21 P1 #3).
        if (
            not in_builder
            and not _IN_BUILDER_LOAD.get()
            and sim is not None
            and not getattr(getattr(holder, "variable", None), "is_neutralized", False)
        ):
            try:
                _p_rt_rec = p_norm if p_norm is not None else pe_periods.period(period)
            except Exception:
                _p_rt_rec = None
            if _p_rt_rec is not None:
                _h_rec = getattr(holder, "_ltss_set_inputs", None)
                holder._ltss_set_inputs = (
                    frozenset(_h_rec) if _h_rec is not None else frozenset()
                ) | {(branch_name, _p_rt_rec)}
            if var_name == "is_child_of_tax_head" and _needs_ltss_invalidation(
                sim, branch_name=branch_name
            ):
                _tok_ic_i = _IN_INVALIDATION.set(True)
                try:
                    _invalidate_ltss_downstream(
                        sim,
                        raw_delete_arrays_orig,
                        set_input,
                        exclude_var=var_name,
                        period=None,
                        branch_name=branch_name,
                    )
                finally:
                    _IN_INVALIDATION.reset(_tok_ic_i)
                _fc_ic = getattr(sim, "_fast_cache", None)
                if isinstance(_fc_ic, dict):
                    _fc_ic.clear()
        # Record genuine runtime rolling-year SSDI inputs AFTER set_input
        # succeeds so rejected writes (e.g. NaN) never alter slot
        # classification or promote a monthly slot to a rolling-year benefit
        # (Batch 13 R15 P1 #1).
        if (
            var_name == "social_security_disability"
            and not in_builder
            and not _IN_BUILDER_LOAD.get()
            and _p_mo_ssdi is not None
            and _p_mo_ssdi.unit == pe_periods.YEAR
            and _p_mo_ssdi.start != _p_mo_ssdi.this_year.start
            and sim is not None
        ):
            _gen_roll = getattr(sim, "_ltss_ssdi_genuine_rolling", None)
            if not isinstance(_gen_roll, set):
                _gen_roll = set()
                sim._ltss_ssdi_genuine_rolling = _gen_roll
            _gen_roll.add((branch_name, _p_mo_ssdi))
            _mo_slots_clr = getattr(sim, "_ltss_ssdi_monthly_phys_slots", None)
            if isinstance(_mo_slots_clr, set):
                _mo_slots_clr.discard((branch_name, _p_mo_ssdi))
        # Record runtime set_input calls on individual countable resources AFTER
        # set_input succeeds so rejected writes (e.g. NaN) never verify a spouse
        # (Batch 13 R12 P1 #11).
        if (
            var_name == "medicaid_ltss_individual_countable_resources"
            and not in_builder
            and not _IN_BUILDER_LOAD.get()
            and sim is not None
        ):
            try:
                _p_ind_rec = p_norm if p_norm is not None else pe_periods.period(period)
            except Exception:
                _p_ind_rec = None
            if _p_ind_rec is not None:
                _ind_res_set = getattr(sim, "_ltss_ind_res_set_inputs", None)
                if not isinstance(_ind_res_set, set):
                    _ind_res_set = set()
                    sim._ltss_ind_res_set_inputs = _ind_res_set
                _ind_res_set.add((branch_name, _p_ind_rec))
                _ind_res_del = getattr(sim, "_ltss_ind_res_deleted_periods", None)
                if isinstance(_ind_res_del, set):
                    _ind_res_del.discard((branch_name, _p_ind_rec))
        if residual is not None and not res_already_same:
            if sim is not None and res_name in sim.tax_benefit_system.variables:
                res_holder = sim.get_holder(res_name)
                if not res_holder.variable.is_neutralized:
                    set_input(res_holder, period, residual, branch_name)
                    _register_sim_input_var(sim, res_name)
        if (
            ov_name is not None
            and not in_builder
            and not holder.variable.is_neutralized
            and not (
                var_name == CSRA_VAR
                and p_norm is not None
                and str(p_norm.start) < "2026-01-01"
            )
            and sim is not None
            and not _is_reformed_in_tbs(sim.tax_benefit_system, var_name, period)
        ):
            if ov_name in sim.tax_benefit_system.variables:
                try:
                    arr64 = _to_float64_array(array)
                except (TypeError, ValueError, OverflowError, SyntaxError):
                    arr64 = None
                if arr64 is not None:
                    ov_holder = sim.get_holder(ov_name)
                    if not ov_holder.variable.is_neutralized:
                        ov_new = arr64.astype(np.float32)
                        if ov_new.ndim == 0 or (
                            ov_new.size == 1
                            and (
                                (
                                    norm_scalar_arr is not None
                                    and norm_scalar_arr.size > 1
                                )
                                or (
                                    prev_arr is not None
                                    and np.asarray(prev_arr).size > 1
                                )
                            )
                        ):
                            if norm_scalar_arr is not None:
                                ov_new = np.full(
                                    norm_scalar_arr.shape,
                                    float(ov_new.item()),
                                    dtype=np.float32,
                                )
                            elif prev_arr is not None:
                                ov_new = np.full(
                                    np.asarray(prev_arr).shape,
                                    float(ov_new.item()),
                                    dtype=np.float32,
                                )
                        ov_res_name = PRECISION_RESIDUAL_MAP.get(ov_name)
                        ov_already_same = False
                        if is_noop_write:
                            try:
                                prev_ov = ov_holder.get_array(
                                    p_norm if p_norm is not None else period,
                                    branch_name=branch_name,
                                )
                                if prev_ov is not None and np.array_equal(
                                    np.asarray(prev_ov),
                                    np.broadcast_to(ov_new, np.asarray(prev_ov).shape),
                                    equal_nan=True,
                                ):
                                    ov_already_same = True
                                    if (
                                        residual is not None
                                        and ov_res_name is not None
                                        and ov_res_name != res_name
                                        and ov_res_name
                                        in sim.tax_benefit_system.variables
                                    ):
                                        ov_rh = sim.get_holder(ov_res_name)
                                        prev_ovr = ov_rh.get_array(
                                            p_norm if p_norm is not None else period,
                                            branch_name=branch_name,
                                        )
                                        if prev_ovr is None or not np.array_equal(
                                            np.asarray(prev_ovr),
                                            np.broadcast_to(
                                                residual, np.asarray(prev_ovr).shape
                                            ),
                                            equal_nan=True,
                                        ):
                                            ov_already_same = False
                                            is_noop_write = False
                                else:
                                    is_noop_write = False
                            except Exception:
                                is_noop_write = False
                        if not ov_already_same:
                            set_input(ov_holder, period, ov_new, branch_name)
                            _register_sim_input_var(sim, ov_name)
                        ov_res_name = PRECISION_RESIDUAL_MAP.get(ov_name)
                        if (
                            not ov_already_same
                            and ov_res_name is not None
                            and ov_res_name != res_name
                            and ov_res_name in sim.tax_benefit_system.variables
                        ):
                            ov_res_holder = sim.get_holder(ov_res_name)
                            if not ov_res_holder.variable.is_neutralized:
                                ov_r_val = (
                                    arr64 - arr64.astype(np.float32).astype(np.float64)
                                ).astype(np.float32)
                                if ov_r_val.ndim == 0 and norm_scalar_arr is not None:
                                    ov_r_val = np.full(
                                        norm_scalar_arr.shape,
                                        float(ov_r_val.item()),
                                        dtype=np.float32,
                                    )
                                set_input(ov_res_holder, period, ov_r_val, branch_name)
                                _register_sim_input_var(sim, ov_res_name)
        m_var = _ALL_MARKER_MAP.get(var_name)
        if m_var is not None and not in_builder and not holder.variable.is_neutralized:
            if sim is not None and m_var in sim.tax_benefit_system.variables:
                sm_holder = sim.get_holder(m_var)
                if not sm_holder.variable.is_neutralized:
                    arr_in = np.asarray(array)
                    if norm_scalar_arr is not None and norm_scalar_arr.ndim > 0:
                        m_val = np.ones(norm_scalar_arr.shape, dtype=bool)
                    elif arr_in.ndim > 0:
                        m_val = np.ones(arr_in.shape, dtype=bool)
                    elif prev_arr is not None and np.asarray(prev_arr).ndim > 0:
                        m_val = np.ones(np.asarray(prev_arr).shape, dtype=bool)
                    else:
                        m_val = True
                    m_already_same = False
                    if is_noop_write:
                        try:
                            target_m_p = p_norm if p_norm is not None else period
                            prev_m = sm_holder.get_array(
                                target_m_p,
                                branch_name=branch_name,
                            )
                            prev_m_in = target_m_p in set(
                                sm_holder.get_input_periods(branch_name=branch_name)
                            )
                            if (
                                prev_m is not None
                                and prev_m_in
                                and np.array_equal(
                                    np.asarray(prev_m, dtype=bool),
                                    np.broadcast_to(m_val, np.asarray(prev_m).shape),
                                )
                            ):
                                m_already_same = True
                            else:
                                is_noop_write = False
                        except Exception:
                            is_noop_write = False
                    if not m_already_same:
                        set_input(sm_holder, period, m_val, branch_name)
                        _register_sim_input_var(sim, m_var)
                    if m_var == SS_MARKER_VAR:
                        p_ss_rec = p_norm if p_norm is not None else period
                        ss_set_rec = getattr(sim, "_ltss_ss_set_inputs", None)
                        if not isinstance(ss_set_rec, set):
                            ss_set_rec = set()
                            sim._ltss_ss_set_inputs = ss_set_rec
                        ss_set_rec.add((branch_name, var_name, p_ss_rec))
                        if var_name == "social_security_disability":
                            try:
                                from policyengine_us.tools.social_security_inputs import (
                                    _initial_social_security_ingress,
                                )

                                is_init_ss = bool(
                                    _initial_social_security_ingress.get()
                                )
                            except Exception:
                                is_init_ss = False
                            if not is_init_ss and not _IN_BUILDER_LOAD.get():
                                try:
                                    p_orig_ssdi = (
                                        p_norm
                                        if p_norm is not None
                                        else pe_periods.period(period)
                                    )
                                    ssdi_rec = getattr(
                                        sim, "_ltss_ssdi_exact_inputs", None
                                    )
                                    if not isinstance(ssdi_rec, dict):
                                        ssdi_rec = {}
                                        sim._ltss_ssdi_exact_inputs = ssdi_rec
                                    ssdi_rec[(branch_name, p_orig_ssdi)] = (
                                        _to_float64_array(array).copy()
                                    )
                                    # Batch 13 R13 P1 #1: rewriting annual or
                                    # rolling-year SSDI after a delete must
                                    # clear the stale deletion record so LTSS
                                    # honors the new value instead of $0.
                                    _ssdi_del_w = getattr(
                                        sim, "_ltss_ssdi_deleted_periods", None
                                    )
                                    if isinstance(_ssdi_del_w, set):
                                        _ssdi_del_w.discard((branch_name, p_orig_ssdi))
                                        if p_orig_ssdi.unit == pe_periods.YEAR:
                                            _ssdi_del_w.difference_update(
                                                {
                                                    it
                                                    for it in _ssdi_del_w
                                                    if it[0] == branch_name
                                                    and (
                                                        it[1] == p_orig_ssdi
                                                        or (
                                                            it[1].start
                                                            >= p_orig_ssdi.start
                                                            and it[1].stop
                                                            <= p_orig_ssdi.stop
                                                        )
                                                    )
                                                }
                                            )
                                except Exception:
                                    pass
                        try:
                            prev_ss_m = sm_holder.get_array(
                                p_ss_rec, branch_name=branch_name
                            )
                            if prev_ss_m is not None:
                                merged_ss_m = np.asarray(
                                    prev_ss_m, dtype=bool
                                ) | np.broadcast_to(
                                    np.asarray(m_val, dtype=bool),
                                    np.asarray(prev_ss_m).shape,
                                )
                                set_input(sm_holder, period, merged_ss_m, branch_name)
                        except Exception:
                            pass
        if ltss_active and not is_noop_write:
            tok_inv = _IN_INVALIDATION.set(True)
            try:
                _invalidate_ltss_downstream(
                    sim,
                    raw_delete_arrays_orig,
                    set_input,
                    exclude_var=var_name,
                    period=None,
                    branch_name=branch_name,
                )
            finally:
                _IN_INVALIDATION.reset(tok_inv)
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision

    delete_arrays = raw_delete_arrays_orig
    if not getattr(delete_arrays, "_clears_ltss_mn_overrides", False):

        @wraps(delete_arrays)
        def delete_arrays_with_ltss_cleanup(holder, period=None, *args, **kwargs):
            var_name = holder.variable.name
            ov_v = SPARSE_OVERRIDE_MAP.get(var_name)
            mk_v = _ALL_MARKER_MAP.get(var_name)
            res_v = PRECISION_RESIDUAL_MAP.get(var_name)
            sim = getattr(holder, "simulation", None)
            if _IN_INVALIDATION.get() or sim is None:
                return delete_arrays(holder, period, *args, **kwargs)
            bn = kwargs.get(
                "branch_name",
                args[0] if args else getattr(sim, "branch_name", "default"),
            )
            had_source_input = bool(holder.get_input_periods(branch_name=bn))
            result = delete_arrays(holder, period, *args, **kwargs)
            cleanup_vars = []
            # Preserve redirected companion override/marker during an internal
            # apply_perturbation sweep of unregistered source variables; public
            # delete_arrays(var) with period=None clears companions too.
            sim_in_vars = getattr(sim, "input_variables", None) or ()
            is_perturbation_empty_sweep = (
                bool(getattr(sim, "_ltss_in_perturbation_sweep", False))
                and period is None
                and not had_source_input
                and ov_v is not None
                and ov_v in sim_in_vars
            )
            if not is_perturbation_empty_sweep:
                if ov_v is not None:
                    cleanup_vars.append(ov_v)
                    ov_r = PRECISION_RESIDUAL_MAP.get(ov_v)
                    if ov_r is not None:
                        cleanup_vars.append(ov_r)
                if var_name == "medicaid_ltss_individual_countable_resources":
                    # Batch 13 R12 P1 #11: clear runtime resource-verification
                    # markers and record deleted period so constructor values
                    # cannot be replayed after deletion.
                    _p_del_ind = (
                        pe_periods.period(period) if period is not None else None
                    )
                    _ind_rt_del = getattr(sim, "_ltss_ind_res_set_inputs", None)
                    if isinstance(_ind_rt_del, set):
                        if _p_del_ind is None:
                            _ind_rt_del.difference_update(
                                {it for it in _ind_rt_del if it[0] == bn}
                            )
                        else:
                            _ind_rt_del.discard((bn, _p_del_ind))
                    _ind_del_rec = getattr(sim, "_ltss_ind_res_deleted_periods", None)
                    if not isinstance(_ind_del_rec, set):
                        _ind_del_rec = set()
                        sim._ltss_ind_res_deleted_periods = _ind_del_rec
                    _ind_del_rec.add((bn, _p_del_ind))
                if mk_v is not None and mk_v not in cleanup_vars:
                    if mk_v == SS_MARKER_VAR:
                        ss_set_rec = getattr(sim, "_ltss_ss_set_inputs", None)
                        p_del_norm = (
                            pe_periods.period(period) if period is not None else None
                        )
                        if isinstance(ss_set_rec, set):
                            if p_del_norm is None:
                                ss_set_rec.difference_update(
                                    {
                                        item
                                        for item in ss_set_rec
                                        if item[0] == bn and item[1] == var_name
                                    }
                                )
                            else:
                                ss_set_rec.discard((bn, var_name, p_del_norm))
                        if var_name == "social_security_disability":
                            # Batch 13 R12 P1 #2: clear any exact SSDI inputs
                            # covered by this deletion so a later monthly write
                            # after a year deletion is never masked.
                            _exact_del = getattr(sim, "_ltss_ssdi_exact_inputs", None)
                            if isinstance(_exact_del, dict):
                                if p_del_norm is None:
                                    for _ek in [k for k in _exact_del if k[0] == bn]:
                                        _exact_del.pop(_ek, None)
                                else:
                                    for _ek in [
                                        k
                                        for k in _exact_del
                                        if k[0] == bn
                                        and (
                                            k[1] == p_del_norm
                                            or (
                                                p_del_norm.unit == pe_periods.YEAR
                                                and k[1].unit == pe_periods.MONTH
                                                and k[1].this_year == p_del_norm
                                            )
                                        )
                                    ]:
                                        _exact_del.pop(_ek, None)
                            # Batch 13 R10 P1-03: record deleted period on this
                            # simulation/branch so deleted constructor monthly
                            # inputs do not survive on clones, and delete the
                            # physical rolling-year slot ONLY if it is NOT a
                            # genuine rolling-year input (either from runtime
                            # set_input or from a YEAR key in situation_input).
                            if p_del_norm is not None:
                                del_rec = getattr(
                                    sim, "_ltss_ssdi_deleted_periods", None
                                )
                                if not isinstance(del_rec, set):
                                    del_rec = set()
                                    sim._ltss_ssdi_deleted_periods = del_rec
                                del_rec.add((bn, p_del_norm))
                            if (
                                p_del_norm is not None
                                and p_del_norm.unit == pe_periods.MONTH
                            ):
                                p_store_del = pe_periods.Period(
                                    (pe_periods.YEAR, p_del_norm.start, 1)
                                )
                                _mo_slots_del = getattr(
                                    sim, "_ltss_ssdi_monthly_phys_slots", None
                                )
                                _is_tracked_mo_slot = (
                                    isinstance(_mo_slots_del, set)
                                    and (bn, p_store_del) in _mo_slots_del
                                )
                                is_genuine_year_slot = False
                                if p_del_norm.start == p_del_norm.this_year.start:
                                    # Batch 13 R14 P1 #3: clean up January-only
                                    # physical slot `year:YYYY` when it came
                                    # from a monthly write (not a genuine
                                    # annual calendar-year input).
                                    if not _is_tracked_mo_slot:
                                        _ss_set_chk = getattr(
                                            sim, "_ltss_ss_set_inputs", None
                                        )
                                        if (
                                            isinstance(_ss_set_chk, set)
                                            and (
                                                bn,
                                                "social_security_disability",
                                                p_store_del,
                                            )
                                            in _ss_set_chk
                                        ):
                                            is_genuine_year_slot = True
                                        else:
                                            _sit_g = getattr(
                                                sim, "situation_input", None
                                            )
                                            _sit_gp = (
                                                _sit_g.get("people", {})
                                                if isinstance(_sit_g, dict)
                                                else {}
                                            )
                                            for _pd_g in _sit_gp.values():
                                                if not isinstance(_pd_g, dict):
                                                    continue
                                                _sv_g = _pd_g.get(
                                                    "social_security_disability"
                                                )
                                                if isinstance(_sv_g, dict):
                                                    for _kg in _sv_g:
                                                        try:
                                                            _pkg = pe_periods.period(
                                                                str(_kg)
                                                            )
                                                        except Exception:
                                                            continue
                                                        if (
                                                            _pkg.unit == pe_periods.YEAR
                                                            and _pkg == p_store_del
                                                        ):
                                                            is_genuine_year_slot = True
                                                            break
                                                if is_genuine_year_slot:
                                                    break
                                else:
                                    gen_roll = getattr(
                                        sim, "_ltss_ssdi_genuine_rolling", None
                                    )
                                    is_genuine_year_slot = (
                                        isinstance(gen_roll, set)
                                        and (bn, p_store_del) in gen_roll
                                    )
                                    if not is_genuine_year_slot:
                                        _sit_g = getattr(sim, "situation_input", None)
                                        _sit_gp = (
                                            _sit_g.get("people", {})
                                            if isinstance(_sit_g, dict)
                                            else {}
                                        )
                                        for _pd_g in _sit_gp.values():
                                            if not isinstance(_pd_g, dict):
                                                continue
                                            _sv_g = _pd_g.get(
                                                "social_security_disability"
                                            )
                                            if isinstance(_sv_g, dict):
                                                for _kg in _sv_g:
                                                    try:
                                                        _pkg = pe_periods.period(
                                                            str(_kg)
                                                        )
                                                    except Exception:
                                                        continue
                                                    if (
                                                        _pkg.unit == pe_periods.YEAR
                                                        and _pkg == p_store_del
                                                    ):
                                                        is_genuine_year_slot = True
                                                        break
                                            if is_genuine_year_slot:
                                                break
                                if not is_genuine_year_slot:
                                    delete_arrays(holder, p_store_del, *args, **kwargs)
                                    if isinstance(
                                        _mo_slots_del, set
                                    ) and p_store_del not in set(
                                        holder.get_input_periods(branch_name=bn)
                                    ):
                                        _mo_slots_del.discard((bn, p_store_del))
                                    # Batch 13 R11 P1 #4: NEVER erase an independently
                                    # supplied social_security_disability_reported input!
                                    if (
                                        "social_security_disability_reported"
                                        in sim.tax_benefit_system.variables
                                    ):
                                        _rep_indep = (
                                            isinstance(ss_set_rec, set)
                                            and (
                                                bn,
                                                "social_security_disability_reported",
                                                p_store_del,
                                            )
                                            in ss_set_rec
                                        )
                                        if not _rep_indep:
                                            _sit_r = getattr(
                                                sim, "situation_input", None
                                            )
                                            _sit_rp = (
                                                _sit_r.get("people", {})
                                                if isinstance(_sit_r, dict)
                                                else {}
                                            )
                                            for _pd_r in _sit_rp.values():
                                                if not isinstance(_pd_r, dict):
                                                    continue
                                                _rv_r = _pd_r.get(
                                                    "social_security_disability_reported"
                                                )
                                                if isinstance(_rv_r, dict):
                                                    for _kr in _rv_r:
                                                        try:
                                                            if (
                                                                pe_periods.period(
                                                                    str(_kr)
                                                                )
                                                                == p_store_del
                                                            ):
                                                                _rep_indep = True
                                                                break
                                                        except Exception:
                                                            continue
                                                if _rep_indep:
                                                    break
                                        if not _rep_indep:
                                            rep_h = sim.get_holder(
                                                "social_security_disability_reported"
                                            )
                                            if rep_h is not None and p_store_del in set(
                                                rep_h.get_input_periods(branch_name=bn)
                                            ):
                                                delete_arrays(
                                                    rep_h,
                                                    p_store_del,
                                                    *args,
                                                    **kwargs,
                                                )
                            ssdi_rec = getattr(sim, "_ltss_ssdi_exact_inputs", None)
                            if isinstance(ssdi_rec, dict):
                                if p_del_norm is None:
                                    for k_ss in [
                                        k_ss for k_ss in ssdi_rec if k_ss[0] == bn
                                    ]:
                                        ssdi_rec.pop(k_ss, None)
                                else:
                                    for k_ss in list(ssdi_rec.keys()):
                                        if k_ss[0] != bn:
                                            continue
                                        pk_ss = k_ss[1]
                                        if pk_ss == p_del_norm or (
                                            p_del_norm.unit != pe_periods.MONTH
                                            and pk_ss.start >= p_del_norm.start
                                            and pk_ss.stop <= p_del_norm.stop
                                        ):
                                            ssdi_rec.pop(k_ss, None)
                        if SS_MARKER_VAR in sim.tax_benefit_system.variables:
                            ss_mk_h = sim.get_holder(SS_MARKER_VAR)
                            target_mk_ps = (
                                [p_del_norm]
                                if p_del_norm is not None
                                else list(ss_mk_h.get_input_periods(branch_name=bn))
                            )
                            n_p = sim.populations["person"].count
                            pids = list(getattr(sim.populations["person"], "ids", ()))
                            sit_p = (
                                sim.situation_input.get("people", {})
                                if isinstance(
                                    getattr(sim, "situation_input", None), dict
                                )
                                else {}
                            )
                            def_in_raw = getattr(sim, "default_input_period", None)
                            def_in_p = None
                            if def_in_raw is not None:
                                try:
                                    def_in_p = pe_periods.period(str(def_in_raw))
                                except Exception:
                                    def_in_p = None
                            for p_mk in target_mk_ps:
                                if p_mk is None:
                                    continue
                                surv = np.zeros(n_p, dtype=bool)
                                for _ss_v in (SS_VAR, *SS_COMPONENT_VARS):
                                    if _ss_v not in sim.tax_benefit_system.variables:
                                        continue
                                    _oh = sim.get_holder(_ss_v)
                                    _has_bn = p_mk in (
                                        set(_oh.get_input_periods(branch_name=bn))
                                        & set(_oh.get_known_periods(branch_name=bn))
                                    )
                                    if not _has_bn:
                                        continue
                                    if (
                                        isinstance(ss_set_rec, set)
                                        and (
                                            bn,
                                            _ss_v,
                                            p_mk,
                                        )
                                        in ss_set_rec
                                    ):
                                        surv[:] = True
                                        continue
                                    if len(pids) == n_p and sit_p:
                                        row_hit = np.zeros(n_p, dtype=bool)
                                        any_hit = False
                                        _ss_keys = (
                                            (_ss_v, _ss_v[:-9])
                                            if _ss_v.endswith("_reported")
                                            else (_ss_v,)
                                        )
                                        for idx_p, pid_p in enumerate(pids):
                                            pd = sit_p.get(pid_p)
                                            if not isinstance(pd, dict):
                                                continue
                                            v_raw = None
                                            for _sk in _ss_keys:
                                                if (
                                                    _sk in pd
                                                    and pd.get(_sk) is not None
                                                ):
                                                    v_raw = pd.get(_sk)
                                                    break
                                            if v_raw is None:
                                                continue
                                            if isinstance(v_raw, dict):
                                                for k_p, v_p in v_raw.items():
                                                    if v_p is None:
                                                        continue
                                                    try:
                                                        pk = pe_periods.period(str(k_p))
                                                    except Exception:
                                                        continue
                                                    if pk == p_mk or (
                                                        p_mk.unit == "year"
                                                        and pk.unit == "year"
                                                        and pk.start.year
                                                        == p_mk.start.year
                                                    ):
                                                        row_hit[idx_p] = True
                                                        any_hit = True
                                                        break
                                            elif def_in_p is not None and (
                                                def_in_p == p_mk
                                                or (
                                                    p_mk.unit == "year"
                                                    and def_in_p.unit == "year"
                                                    and def_in_p.start.year
                                                    == p_mk.start.year
                                                )
                                            ):
                                                row_hit[idx_p] = True
                                                any_hit = True
                                        surv = surv | (
                                            row_hit
                                            if any_hit
                                            else np.ones(n_p, dtype=bool)
                                        )
                                    else:
                                        surv[:] = True
                                tok_ss = _IN_INVALIDATION.set(True)
                                try:
                                    if np.any(surv):
                                        set_input(ss_mk_h, p_mk, surv, bn)
                                    else:
                                        delete_arrays(ss_mk_h, p_mk, *args, **kwargs)
                                finally:
                                    _IN_INVALIDATION.reset(tok_ss)
                    else:
                        cleanup_vars.append(mk_v)
                if res_v is not None and res_v not in cleanup_vars:
                    cleanup_vars.append(res_v)
            should_inv = (
                not var_name.endswith("_precision_residual")
                and not var_name.endswith("_explicit_marker")
                and not var_name.endswith("_explicit_input_marker")
                and _needs_ltss_invalidation(sim, branch_name=bn)
            )
            tok_inv = _IN_INVALIDATION.set(True)
            try:
                for cv in cleanup_vars:
                    if cv in sim.tax_benefit_system.variables:
                        ch = sim.get_holder(cv)
                        if ch is not None:
                            delete_arrays(ch, period, *args, **kwargs)
                if should_inv:
                    _invalidate_ltss_downstream(
                        sim,
                        delete_arrays,
                        set_input,
                        exclude_var=var_name,
                        period=None,
                        branch_name=bn,
                    )
            finally:
                _IN_INVALIDATION.reset(tok_inv)
            return result

        delete_arrays_with_ltss_cleanup._clears_ltss_mn_overrides = True
        Holder.delete_arrays = delete_arrays_with_ltss_cleanup

    from policyengine_core.simulations.simulation import Simulation as CoreSimulation

    orig_clone_ssdi = getattr(CoreSimulation, "clone", None)
    if callable(orig_clone_ssdi) and not getattr(
        orig_clone_ssdi, "_deepcopies_ltss_ssdi_exact", False
    ):

        @wraps(orig_clone_ssdi)
        def clone_with_ltss_ssdi_copy(self, *args, **kwargs):
            cloned = orig_clone_ssdi(self, *args, **kwargs)
            src_ssdi = getattr(self, "_ltss_ssdi_exact_inputs", None)
            if isinstance(src_ssdi, dict):
                cloned._ltss_ssdi_exact_inputs = {
                    k: (v.copy() if hasattr(v, "copy") else v)
                    for k, v in src_ssdi.items()
                }
            src_ss_set = getattr(self, "_ltss_ss_set_inputs", None)
            if isinstance(src_ss_set, set):
                cloned._ltss_ss_set_inputs = set(src_ss_set)
            src_ssdi_del = getattr(self, "_ltss_ssdi_deleted_periods", None)
            if isinstance(src_ssdi_del, set):
                cloned._ltss_ssdi_deleted_periods = set(src_ssdi_del)
            src_mo_slots = getattr(self, "_ltss_ssdi_monthly_phys_slots", None)
            if isinstance(src_mo_slots, set):
                cloned._ltss_ssdi_monthly_phys_slots = set(src_mo_slots)
            src_gen_roll = getattr(self, "_ltss_ssdi_genuine_rolling", None)
            if isinstance(src_gen_roll, set):
                cloned._ltss_ssdi_genuine_rolling = set(src_gen_roll)
            src_ind_res = getattr(self, "_ltss_ind_res_set_inputs", None)
            if isinstance(src_ind_res, set):
                cloned._ltss_ind_res_set_inputs = set(src_ind_res)
            if getattr(self, "_ltss_ssdi_fork_initialized", False):
                cloned._ltss_ssdi_fork_initialized = True
            return cloned

        clone_with_ltss_ssdi_copy._deepcopies_ltss_ssdi_exact = True
        CoreSimulation.clone = clone_with_ltss_ssdi_copy

    orig_get_branch_ssdi = getattr(CoreSimulation, "get_branch", None)
    if callable(orig_get_branch_ssdi) and not getattr(
        orig_get_branch_ssdi, "_snapshots_ltss_ssdi_branch", False
    ):

        @wraps(orig_get_branch_ssdi)
        def get_branch_with_ltss_ssdi_snapshot(self, name, *args, **kwargs):
            existed = name in getattr(self, "branches", {})
            child = orig_get_branch_ssdi(self, name, *args, **kwargs)
            if not existed:
                child_bn = getattr(child, "branch_name", name)
                # Snapshot parent's active exact SSDI inputs and deletion sets at
                # fork time so later parent mutations never bleed into this child.
                snap_exact = {}
                snap_del = set()
                snap_ind = set()
                snap_mo_slots = set()
                snap_ss_set = set()
                snap_gen_roll = set()
                anc = []
                cur_a = self
                seen_a = set()
                while cur_a is not None and id(cur_a) not in seen_a:
                    seen_a.add(id(cur_a))
                    anc.append(cur_a)
                    if getattr(cur_a, "_ltss_ssdi_fork_initialized", False):
                        break
                    cur_a = getattr(cur_a, "parent_branch", None)
                for a_obj in reversed(anc):
                    a_bn = getattr(a_obj, "branch_name", "default")
                    a_ex = getattr(a_obj, "_ltss_ssdi_exact_inputs", None)
                    if isinstance(a_ex, dict):
                        for (rb, pk), arr_v in a_ex.items():
                            if rb == a_bn or rb == "default":
                                snap_exact[(child_bn, pk)] = (
                                    arr_v.copy() if hasattr(arr_v, "copy") else arr_v
                                )
                    a_del = getattr(a_obj, "_ltss_ssdi_deleted_periods", None)
                    if isinstance(a_del, set):
                        for rb, pk in a_del:
                            if rb == a_bn or rb == "default":
                                snap_del.add((child_bn, pk))
                                snap_exact.pop((child_bn, pk), None)
                    a_mo_sl = getattr(a_obj, "_ltss_ssdi_monthly_phys_slots", None)
                    if isinstance(a_mo_sl, set):
                        for rb, pk in a_mo_sl:
                            if rb == a_bn or rb == "default":
                                snap_mo_slots.add((child_bn, pk))
                    a_gr = getattr(a_obj, "_ltss_ssdi_genuine_rolling", None)
                    if isinstance(a_gr, set):
                        for rb, pk in a_gr:
                            if rb == a_bn or rb == "default":
                                snap_gen_roll.add((child_bn, pk))
                    a_ss_s = getattr(a_obj, "_ltss_ss_set_inputs", None)
                    if isinstance(a_ss_s, set):
                        for rb, vn_s, pk in a_ss_s:
                            if rb == a_bn or rb == "default":
                                snap_ss_set.add((child_bn, vn_s, pk))
                    a_ind = getattr(a_obj, "_ltss_ind_res_set_inputs", None)
                    if isinstance(a_ind, set):
                        for rb, pk in a_ind:
                            if rb == a_bn or rb == "default":
                                snap_ind.add((child_bn, pk))
                child._ltss_ssdi_exact_inputs = snap_exact
                child._ltss_ssdi_deleted_periods = snap_del
                if snap_mo_slots:
                    child._ltss_ssdi_monthly_phys_slots = snap_mo_slots
                if snap_gen_roll:
                    child._ltss_ssdi_genuine_rolling = snap_gen_roll
                if snap_ss_set:
                    child._ltss_ss_set_inputs = snap_ss_set
                if snap_ind:
                    child._ltss_ind_res_set_inputs = snap_ind
                child._ltss_ssdi_fork_initialized = True
            return child

        get_branch_with_ltss_ssdi_snapshot._snapshots_ltss_ssdi_branch = True
        CoreSimulation.get_branch = get_branch_with_ltss_ssdi_snapshot


def ma_verified_ssi_and_eaedc_flags(person, period, branch_name="default"):
    """Return ``(ma_verified_ssi, ma_verified_eaedc)`` person-level boolean masks.

    - ``ma_verified_ssi``: tagged ``medicaid_ltss_ssi_income > 0``,
      ``receives_ssi_for_period``, or verified person-level ``ssi > 0`` input.
    - ``ma_verified_eaedc``: person-level ``ma_medicaid_ltss_receives_eaedc``, or
      verified ``ma_eaedc > 0`` input ONLY for sole-person SPM units (never
      attributing a multi-person SPM-unit EAEDC grant to every member).
    """
    sim = getattr(person, "simulation", None)
    n_p = person.count
    ma_ssi = (
        np.asarray(person("medicaid_ltss_ssi_income", period), dtype=np.float64) > 0.0
    ) | receives_ssi_for_period(person, period, branch_name=branch_name)
    ma_eaedc_p = np.asarray(
        person("ma_medicaid_ltss_receives_eaedc", period), dtype=bool
    )
    if sim is not None:
        if "ssi" in sim.tax_benefit_system.variables:
            _gh = person.get_holder("ssi")
            if _gh is not None and any(
                gp == period or gp.contains(period)
                for gp in _gh.get_input_periods(branch_name=branch_name)
            ):
                ma_ssi = ma_ssi | (
                    np.asarray(person("ssi", period), dtype=np.float64) > 0.0
                )
        if "ma_eaedc" in sim.tax_benefit_system.variables:
            _eh = person.spm_unit.get_holder("ma_eaedc")
            if _eh is not None and any(
                gp == period or gp.contains(period)
                for gp in _eh.get_input_periods(branch_name=branch_name)
            ):
                sole_spm = np.asarray(person.spm_unit.nb_persons(), dtype=np.int64) == 1
                ma_eaedc_p = ma_eaedc_p | (
                    sole_spm
                    & (
                        np.asarray(
                            person.spm_unit("ma_eaedc", period), dtype=np.float64
                        )
                        > 0.0
                    )
                )
    return ma_ssi, ma_eaedc_p
