"""Precision residual capture and sparse override preprocessing for LTSS MN inputs."""

import numbers
from contextvars import ContextVar
from copy import deepcopy
from functools import wraps

import numpy as np
from policyengine_core import periods as pe_periods
from policyengine_core.holders import Holder
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import eval_expression
from policyengine_core.variables import QuantityType

_IN_BUILDER_LOAD = ContextVar("_ltss_mn_in_builder_load", default=False)
_IN_INVALIDATION = ContextVar("_ltss_mn_in_invalidation", default=False)
_CURRENT_BUILD_META = ContextVar("_ltss_mn_build_meta", default=None)

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income_override": (
        "medicaid_ltss_gross_unearned_income_override_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income_override": (
        "medicaid_ltss_gross_earned_income_override_precision_residual"
    ),
    "medicaid_ltss_medically_needy_expenses": (
        "medicaid_ltss_medically_needy_expenses_precision_residual"
    ),
    "medicaid_ltss_cost_of_care": "medicaid_ltss_cost_of_care_precision_residual",
    "medicaid_ltss_countable_income_override": (
        "medicaid_ltss_countable_income_override_precision_residual"
    ),
    "medicaid_ltss_countable_income": (
        "medicaid_ltss_countable_income_precision_residual"
    ),
    "va_medicaid_ltss_home_tax_assessed_value": (
        "va_medicaid_ltss_home_tax_assessed_value_precision_residual"
    ),
    "medicaid_ltss_home_market_value": (
        "medicaid_ltss_home_market_value_precision_residual"
    ),
    "medicaid_ltss_home_encumbrances": (
        "medicaid_ltss_home_encumbrances_precision_residual"
    ),
    "medicaid_ltss_unearned_income_deposited_to_qit": (
        "medicaid_ltss_unearned_income_deposited_to_qit_precision_residual"
    ),
    "medicaid_ltss_earned_income_deposited_to_qit": (
        "medicaid_ltss_earned_income_deposited_to_qit_precision_residual"
    ),
    "medicaid_ltss_qit_adjusted_earned_income": (
        "medicaid_ltss_qit_adjusted_earned_income_precision_residual"
    ),
    "medicaid_ltss_csra": "medicaid_ltss_csra_precision_residual",
    "medicaid_ltss_csra_override": "medicaid_ltss_csra_override_precision_residual",
    "va_medicaid_ltss_prior_period_unpaid_medical_bills": (
        "va_medicaid_ltss_prior_period_unpaid_medical_bills_precision_residual"
    ),
    "va_medicaid_ltss_incurred_institutional_expenses": (
        "va_medicaid_ltss_incurred_institutional_expenses_precision_residual"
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

DIRECT_GROSS_OVERRIDE_MAP = {
    "medicaid_ltss_gross_unearned_income": "medicaid_ltss_gross_unearned_income_override",
    "medicaid_ltss_gross_earned_income": "medicaid_ltss_gross_earned_income_override",
}

SPARSE_ALWAYS_FORMULA_VARS = (
    "medicaid_ltss_qit_adjusted_unearned_income",
    "medicaid_ltss_qit_adjusted_earned_income",
    "medicaid_ltss_qit_adjusted_needs_based_income",
    "medicaid_ltss_interest_income",
    "medicaid_ltss_dividend_income",
)

SPARSE_EXPLICIT_MARKER_MAP = {
    "medicaid_ltss_countable_income": (
        "medicaid_ltss_countable_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_gross_unearned_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_gross_earned_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_qit_adjusted_unearned_income": (
        "medicaid_ltss_qit_adjusted_unearned_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_qit_adjusted_earned_income": (
        "medicaid_ltss_qit_adjusted_earned_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_qit_adjusted_needs_based_income": (
        "medicaid_ltss_qit_adjusted_needs_based_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_interest_income": (
        "medicaid_ltss_interest_income_sparse_explicit_marker"
    ),
    "medicaid_ltss_dividend_income": (
        "medicaid_ltss_dividend_income_sparse_explicit_marker"
    ),
}

CARRY_FORWARD_MONTHLY_VARS = (
    "medicaid_ltss_reported_gross_unearned_income",
    "medicaid_ltss_reported_gross_earned_income",
    "medicaid_ltss_cost_of_care",
    "medicaid_ltss_state_local_needs_based_assistance",
    "medicaid_ltss_needs_based_income",
    "medicaid_ltss_countable_interest_and_dividend_income",
    "va_medicaid_ltss_home_tax_assessed_value",
    "medicaid_ltss_home_market_value",
    "medicaid_ltss_home_encumbrances",
    "va_medicaid_ltss_locality_group",
)
MN_EXPENSES_VAR = "medicaid_ltss_medically_needy_expenses"
CARRY_SYNTH_BITMASK_VAR = "medicaid_ltss_carry_forward_synth_bitmask"
SETTING_EXPLICIT_BIT = 1 << 28
HOSP_EXPLICIT_BIT = 1 << 29
CARRY_FORWARD_VAR_BITS = {
    v_name: (1 << idx)
    for idx, v_name in enumerate(CARRY_FORWARD_MONTHLY_VARS + (MN_EXPENSES_VAR,))
}

INVALIDATION_TRIGGER_VARS = (
    set(PRECISION_RESIDUAL_MAP)
    | set(CARRY_FORWARD_MONTHLY_VARS)
    | {
        "medicaid_ltss_countable_income",
        "medicaid_ltss_countable_interest_and_dividend_income",
        "va_medicaid_ltss_incurred_institutional_expenses",
        "medicaid_ltss_medically_needy_expenses",
        "medicaid_ltss_va_aid_and_attendance_income",
        "medicaid_ltss_excluded_non_income",
        "medicaid_ltss_impairment_related_work_expenses",
        "medicaid_ltss_excluded_impairment_related_work_expenses",
        "medicaid_ltss_is_ssi_regularly_attending_student",
        "medicaid_ltss_prior_month_student_exclusion_eligible",
        "medicaid_ltss_blind_work_expenses",
        "medicaid_ltss_received_blind_payments_before_age_65",
        "va_medicaid_ltss_prior_blind_medicaid_or_state_plan_month_before_age_65",
        "pa_medicaid_ltss_prior_blind_ma_within_12m_before_age_65",
        "pa_medicaid_ltss_erroneously_denied_blind_ma_within_24m_before_age_65",
        "pa_medicaid_ltss_prior_disability_medicaid_before_age_65",
        "va_medicaid_ltss_is_qualifying_foster_care_18_to_20",
        "medicaid_ltss_home_market_value",
        "medicaid_ltss_home_market_value_cents",
        "medicaid_ltss_home_encumbrances",
        "medicaid_ltss_home_encumbrances_cents",
        "medicaid_ltss_home_ownership_share",
        "medicaid_ltss_home_occupied_by_spouse",
        "medicaid_ltss_home_occupied_by_child_under_21",
        "medicaid_ltss_home_occupied_by_blind_or_disabled_child",
        "medicaid_ltss_grandfathered_pre_2006_home_equity",
        "medicaid_ltss_is_hospital_inpatient",
        "medicaid_ltss_is_initial_eligibility_determination",
        "pa_medicaid_ltss_mno_budget_months",
        "pa_medicaid_ltss_mno_budget_start_offset",
        "pa_medicaid_ltss_mno_shortened_budget_permitted",
        "pa_medicaid_ltss_mno_health_insurance_premiums",
    }
)

INVALIDATED_DEPENDENT_VARS = (
    "medicaid_ltss_va_aid_and_attendance_income",
    "medicaid_ltss_excluded_impairment_related_work_expenses",
    "medicaid_ltss_gross_unearned_income",
    "medicaid_ltss_gross_earned_income",
    "medicaid_ltss_qit_adjusted_unearned_income",
    "medicaid_ltss_qit_adjusted_earned_income",
    "medicaid_ltss_qit_adjusted_needs_based_income",
    "medicaid_ltss_qit_adjusted_income",
    "medicaid_ltss_individual_countable_income",
    "medicaid_ltss_countable_income",
    "medicaid_ltss_financial_pathway",
    "is_medicaid_ltss_income_eligible",
    "medicaid_ltss_csra",
    "medicaid_ltss_csra_resource_eligible",
    "medicaid_ltss_home_equity_eligible",
    "is_medicaid_ltss_financial_threshold_eligible",
)

UPSTREAM_INVALIDATION_VARS = {
    "ssi",
    "ssi_earned_income",
    "ssi_unearned_income",
    "ssi_countable_earned_income",
    "ssi_countable_unearned_income",
    "age",
    "monthly_age",
    "birth_year",
    "social_security_birth_month",
    "social_security_birth_day",
    "is_blind",
    "meets_ssi_disability_criteria",
    "is_ssi_aged_blind_disabled",
    "is_full_time_student",
    "state_code",
    "state_fips",
    "county_fips",
    "county",
    "county_str",
    "employment_income",
    "self_employment_income",
    "pension_income",
    "social_security",
    "interest_income",
    "dividend_income",
    "ordinary_dividend_income",
    "is_medicare_eligible",
    "medicare_enrolled",
    "ssi_engaged_in_sga",
    "is_ssi_disabled",
    "social_security_disability",
    "medicaid_ltss_csra",
    "medicaid_ltss_csra_override",
    "medicaid_ltss_countable_resources",
    "medicaid_ltss_community_spouse_countable_resources",
}


def _root_sim(sim):
    cur = sim
    seen = set()
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        parent = getattr(cur, "parent_branch", None)
        if parent is None:
            return cur
        cur = parent
    return sim


def _has_cached_ltss(sim):
    if sim is None:
        return False
    if getattr(sim, "_ltss_ever_computed", False):
        return True
    bn = getattr(sim, "branch_name", "default")
    for up_v in (
        "ssi_unearned_income",
        "ssi_earned_income",
    ):
        try:
            h = sim.get_holder(up_v)
            if h is not None:
                known = set(h.get_known_periods(branch_name=bn))
                inp = set(h.get_input_periods(branch_name=bn))
                if known - inp:
                    return True
        except Exception:
            pass
    return False


_LTSS_BRANCH_UPSTREAM_NON_LTSS = frozenset(
    {
        "age",
        "birth_year",
        "social_security_birth_month",
        "social_security_birth_day",
        "monthly_age",
        "is_ssi_aged_blind_disabled",
        "is_in_foster_care",
        "is_child_of_medicaid_caretaker",
        "current_pregnancy_month",
        "pregnant_months",
        "is_pregnant",
        "state_code",
        "state_code_str",
        "county",
        "county_str",
        "county_fips",
    }
)


def _should_invalidate_ltss(var_name, sim=None):
    if var_name.endswith("_precision_residual") or var_name.endswith(
        "_explicit_marker"
    ):
        return False
    if sim is None:
        return False
    # On the root simulation even a non-Medicaid calculation (e.g. SNAP)
    # can depend on a previously read monthly or yearly age. Core already
    # invalidates dependencies on branches.
    root_age_change = (
        var_name in (AGE_VAR, MONTHLY_AGE_VAR)
        and getattr(sim, "_ltss_init_done", False)
        and getattr(sim, "parent_branch", None) is None
    )
    if not root_age_change and not _has_cached_ltss(sim):
        return False
    if getattr(sim, "_calculations_in_flight", 0) > 0:
        return False
    try:
        from policyengine_core.simulations.simulation import (
            _formula_simulation as _fs_mn,
        )

        if _fs_mn.get() is not None:
            return False
    except Exception:
        pass
    if (
        getattr(sim, "parent_branch", None) is not None
        and "medicaid_ltss" not in var_name
        and var_name not in _LTSS_BRANCH_UPSTREAM_NON_LTSS
    ):
        return False
    return True


COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
_INCOME_COMPANIONS = frozenset(
    (COUNTABLE_INCOME_OVERRIDE_VAR, *DIRECT_GROSS_OVERRIDE_MAP.values())
)
_INCOME_COMPANION_BY_SOURCE = {
    COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_OVERRIDE_VAR,
    **DIRECT_GROSS_OVERRIDE_MAP,
}
MN_EXPENSES_VAR = "medicaid_ltss_medically_needy_expenses"
MN_EXPENSES_MARKER_VAR = "medicaid_ltss_medically_needy_expenses_explicit_marker"
VA_OLD_BILLS_VAR = "va_medicaid_ltss_prior_period_unpaid_medical_bills"
VA_OLD_BILLS_MARKER_VAR = (
    "va_medicaid_ltss_prior_period_unpaid_medical_bills_explicit_marker"
)
STUDENT_REG_VAR = "medicaid_ltss_is_ssi_regularly_attending_student"
STUDENT_REG_MARKER_VAR = (
    "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker"
)
PRIOR_ELIG_VAR = "medicaid_ltss_prior_month_student_exclusion_eligible"
PRIOR_ELIG_MARKER_VAR = (
    "medicaid_ltss_prior_month_student_exclusion_eligible_explicit_marker"
)
AGE_VAR = "age"
AGE_MARKER_VAR = "medicaid_ltss_age_explicit_marker"
BIRTH_YEAR_VAR = "birth_year"
BIRTH_YEAR_MARKER_VAR = "medicaid_ltss_birth_year_explicit_marker"
ABD_VAR = "is_ssi_aged_blind_disabled"
ABD_MARKER_VAR = "medicaid_ltss_abd_explicit_marker"

COUNTABLE_INCOME_MARKER_VAR = "medicaid_ltss_countable_income_explicit_marker"
COST_OF_CARE_VAR = "medicaid_ltss_cost_of_care"
COST_OF_CARE_MARKER_VAR = "medicaid_ltss_cost_of_care_explicit_marker"
MONTHLY_AGE_VAR = "monthly_age"
MONTHLY_AGE_MARKER_VAR = "medicaid_ltss_monthly_age_explicit_marker"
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
SS_MARKER_VAR = "medicaid_ltss_social_security_explicit_marker"
CR_VAR = "medicaid_ltss_countable_resources"
CR_MARKER_VAR = "medicaid_ltss_countable_resources_explicit_marker"
CS_CR_VAR = "medicaid_ltss_community_spouse_countable_resources"
CS_CR_MARKER_VAR = "medicaid_ltss_community_spouse_countable_resources_explicit_marker"
CSRA_VAR = "medicaid_ltss_csra"
CSRA_OVERRIDE_VAR = "medicaid_ltss_csra_override"
CSRA_MARKER_VAR = "medicaid_ltss_csra_explicit_marker"

_YEAR_MARKER_VARS = (
    AGE_VAR,
    ABD_VAR,
    MC_ELIG_VAR,
    MC_ENR_VAR,
    SSI_SGA_VAR,
    SSI_DIS_VAR,
    SS_VAR,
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
    GROSS_U_VAR: GROSS_U_MARKER_VAR,
    GROSS_E_VAR: GROSS_E_MARKER_VAR,
    SS_VAR: SS_MARKER_VAR,
    CR_VAR: CR_MARKER_VAR,
    CS_CR_VAR: CS_CR_MARKER_VAR,
    CSRA_VAR: CSRA_MARKER_VAR,
    COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_MARKER_VAR,
}


def receives_ssi_for_period(person, target_period, branch_name="default"):
    """Return per-person receives_ssi strictly for target_period (or its year/formula), blocking prior-month auto-carryover."""
    sim = getattr(person, "simulation", None)
    if sim is None or "receives_ssi" not in sim.tax_benefit_system.variables:
        return np.zeros(person.count, dtype=bool)
    h = person.get_holder("receives_ssi")
    in_ps = (
        set(h.get_input_periods(branch_name=branch_name))
        & set(h.get_known_periods(branch_name=branch_name))
        if h is not None
        else set()
    )
    v_obj = sim.tax_benefit_system.variables.get("receives_ssi")
    has_calc = v_obj is not None and (
        v_obj.get_formula(target_period) is not None
        or getattr(v_obj, "adds", None) is not None
        or getattr(v_obj, "subtracts", None) is not None
    )
    if target_period in in_ps or target_period.this_year in in_ps or has_calc:
        return np.asarray(person("receives_ssi", target_period), dtype=bool)
    return np.zeros(person.count, dtype=bool)


def compute_ltss_month_age(
    person, p_target, branch_name="default", calendar_month_attainment=False
):
    """Compute per-person SSA or calendar-month age and explicit-age presence mask."""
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

    def _prior_input_periods(holder_obj, target_yr):
        if holder_obj is None:
            return []
        in_ps = [
            ip
            for ip in holder_obj.get_input_periods(branch_name=branch_name)
            if ip.start <= target_yr.start
        ]
        return sorted(in_ps, key=lambda ip: (ip.start, ip.stop))

    n_p = person.count
    age_in_ps = _prior_input_periods(age_h, yr_t)
    by_in_ps = _prior_input_periods(by_h, yr_t)
    bm_in_ps = _prior_input_periods(bm_h, yr_t)
    bd_in_ps = _prior_input_periods(bd_h, yr_t)
    ma_in = ma_h is not None and (
        p_target in set(ma_h.get_input_periods(branch_name=branch_name))
    )

    age_arr = np.asarray(person("age", yr_t), dtype=np.float64).copy()
    row_has_age = np.zeros(n_p, dtype=bool)
    age_m_in_ps = (
        set(age_m_h.get_input_periods(branch_name=branch_name))
        if age_m_h is not None
        else set()
    )
    for ip in age_in_ps:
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

    bm_arr = np.asarray(
        person("social_security_birth_month", yr_t), dtype=np.int64
    ).copy()
    for ip in bm_in_ps:
        raw_bm = bm_h.get_array(ip, branch_name=branch_name)
        if raw_bm is None:
            continue
        raw_bm_i = np.asarray(raw_bm, dtype=np.int64)
        bm_arr = np.where(raw_bm_i > 0, raw_bm_i, bm_arr)

    bd_arr = np.asarray(
        person("social_security_birth_day", yr_t), dtype=np.int64
    ).copy()
    for ip in bd_in_ps:
        raw_bd = bd_h.get_array(ip, branch_name=branch_name)
        if raw_bd is None:
            continue
        raw_bd_i = np.asarray(raw_bd, dtype=np.int64)
        bd_arr = np.where(raw_bd_i > 0, raw_bd_i, bd_arr)

    # SSA POMS GN 00302.400 / 20 CFR § 416.120(c)(4): a person attains an age
    # the day before their birthday, so someone born on the 2nd of a month
    # attains age 65 on the 1st of that month and is aged for the full month.
    # For states testing age attainment within the calendar month (MI BEM 240
    # p. 4; WI MEH § 2.8.1), calendar_month_attainment=True treats any birthday
    # during the calendar month as attaining that age for the month.
    has_bm = bm_arr > 0
    eff_bd = np.where(bd_arr > 0, bd_arr, 3)
    cm = p_target.start.month
    if calendar_month_attainment:
        before_bday = cm < bm_arr
    else:
        before_bday = (cm < bm_arr) | ((cm == bm_arr) & (eff_bd > 2))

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
    if (
        sim is not None
        and "medicaid_ltss_gross_earned_income_override_precision_residual"
        in sim.tax_benefit_system.variables
    ):
        ge_ov_res = np.asarray(
            person(
                "medicaid_ltss_gross_earned_income_override_precision_residual",
                target_period,
            ),
            dtype=np.float64,
        )
        ge_res = np.where(
            (person("medicaid_ltss_gross_earned_income_override", target_period) >= 0)
            & (ge_ov_res != 0.0),
            ge_ov_res,
            ge_res,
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


def ltss_is_abolished(variable, period, parameters, exact_input=False):
    """A converted amount is off only if all contributing periods are off.

    When an exact input is stored at ``period``, Core checks ``period``'s own
    switch instead of converting ``period`` to ``variable.definition_period``.
    """
    from policyengine_core.simulations.simulation import _untraced

    def switched_off(source):
        try:
            return bool(_untraced(parameters(source)).gov.abolitions[variable.name])
        except (AttributeError, KeyError):
            # Like Core, allow variables without an abolition parameter.
            return False

    if exact_input:
        return switched_off(period)
    unit = variable.definition_period
    if unit == pe_periods.MONTH and period.unit == pe_periods.YEAR:
        months = period.get_subperiods(pe_periods.MONTH)
        if variable.quantity_type == QuantityType.STOCK:
            return switched_off(months[-1])
        return all(switched_off(month) for month in months)
    if unit == pe_periods.YEAR and period.unit == pe_periods.MONTH:
        period = period.this_year
    return switched_off(period)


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
            if ltss_is_abolished(cv, p_check, tax_benefit_system.parameters):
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


def _canon_period_str(p_val):
    try:
        return str(pe_periods.period(str(p_val)))
    except Exception:
        return str(p_val)


def _is_2026_or_later(period_str):
    try:
        return str(pe_periods.period(str(period_str)).start) >= "2026-01-01"
    except Exception:
        return False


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


def _period_dict(raw_val, default_period):
    if isinstance(raw_val, dict):
        return {str(k): v for k, v in raw_val.items() if v is not None}
    if raw_val is not None and default_period is not None:
        return {str(default_period): raw_val}
    return {}


def _is_var_reformed(tax_benefit_system, var_name, period_obj=None):
    if tax_benefit_system is None:
        return False
    try:
        from policyengine_us.system import system as _baseline_system

        if tax_benefit_system is _baseline_system:
            return False
        v_obj = tax_benefit_system.variables.get(var_name)
        b_obj = _baseline_system.variables.get(var_name)
        if v_obj is None or b_obj is None:
            return True
        if (
            getattr(v_obj, "is_neutralized", False)
            or getattr(v_obj, "is_deleted", False)
            or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
            or getattr(v_obj, "subtracts", None) != getattr(b_obj, "subtracts", None)
            or getattr(v_obj, "defined_for", None)
            != getattr(b_obj, "defined_for", None)
            or getattr(v_obj, "default_value", None)
            != getattr(b_obj, "default_value", None)
        ):
            return True
        v_end = getattr(v_obj, "end", None)
        b_end = getattr(b_obj, "end", None)
        if v_end != b_end:
            if period_obj is None:
                return True
            ps = str(period_obj.start)
            if (v_end is not None and str(v_end) < ps) != (
                b_end is not None and str(b_end) < ps
            ):
                return True
        if period_obj is not None:
            if ltss_is_abolished(v_obj, period_obj, tax_benefit_system.parameters):
                return True
            v_fn = v_obj.get_formula(period_obj)
            b_fn = b_obj.get_formula(period_obj)
            if v_fn is not b_fn and (
                v_fn is None
                or b_fn is None
                or getattr(v_fn, "__code__", None) != getattr(b_fn, "__code__", None)
            ):
                return True
            return False
        v_forms = getattr(v_obj, "formulas", {}) or {}
        b_forms = getattr(b_obj, "formulas", {}) or {}
        if set(v_forms.keys()) != set(b_forms.keys()):
            return True
        for fk, v_fn in v_forms.items():
            b_fn = b_forms.get(fk)
            if v_fn is not b_fn and (
                getattr(v_fn, "__code__", None) != getattr(b_fn, "__code__", None)
            ):
                return True
        try:
            ab_node = tax_benefit_system.parameters.gov.abolitions
            if var_name in ab_node.children:
                child = ab_node.children[var_name]
                if any(bool(v.value) for v in getattr(child, "values_list", ())):
                    return True
        except Exception:
            pass
    except Exception:
        return False
    return False


_PREPROCESS_RELEVANT_KEYS = frozenset(
    (
        set(PRECISION_RESIDUAL_MAP)
        | set(CARRY_FORWARD_MONTHLY_VARS)
        | set(DIRECT_GROSS_OVERRIDE_MAP)
        | set(_ALL_MARKER_MAP)
        | {
            COUNTABLE_INCOME_VAR,
            MN_EXPENSES_VAR,
            STUDENT_REG_VAR,
            PRIOR_ELIG_VAR,
            BIRTH_YEAR_VAR,
            ABD_VAR,
            "social_security_birth_month",
            "social_security_birth_day",
        }
    )
    - {AGE_VAR}
)


def _age_val_has_zero(raw_age):
    if isinstance(raw_age, dict):
        return any(v == 0 or v == 0.0 for v in raw_age.values() if v is not None)
    return raw_age == 0 or raw_age == 0.0


def preprocess_ltss_mn_situation(
    situation, default_period=None, tax_benefit_system=None
):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit 2026+ per-person medicaid_ltss_countable_income inputs
       and sparse direct medicaid_ltss_gross_{unearned,earned}_income inputs
       into per-person override variables so Core does not skip the derived
       formula for non-overridden rows in mixed-person simulations.
    2. Preserve per-person carry-forward across multi-period monthly LTSS
       inputs when another household supplies a later month (recording
       synthesized carry-forward slots for post-build set_input propagation).
    3. Record explicit input months for medicaid_ltss_medically_needy_expenses
       so VA/PA do not carry one-time expenses across months while WA retains
       recurring-expense carry-forward.
    4. Compute float64-minus-float32 precision residuals for currency inputs
       (exact axis residuals for any count >= 1 are computed in expand_axes).
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    axes = situation.get("axes")
    ci_axis_periods = set()
    has_relevant_axis = False
    if isinstance(axes, (list, tuple)):
        for dim in axes:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if not isinstance(ax, dict):
                    continue
                ax_name = ax.get("name")
                if ax_name == COUNTABLE_INCOME_VAR:
                    ax_p_c = ax.get("period") or default_period
                    if ax_p_c is not None:
                        ci_axis_periods.add(_canon_period_str(ax_p_c))
                if (
                    ax_name in _PREPROCESS_RELEVANT_KEYS
                    or ax_name == AGE_VAR
                    or (isinstance(ax_name, str) and "medicaid_ltss" in ax_name)
                ):
                    has_relevant_axis = True
    needs_copy = has_relevant_axis
    if not needs_copy:
        saw_age = False
        missing_age = False
        for p_data in people.values():
            if not isinstance(p_data, dict):
                continue
            for k in p_data:
                if k in _PREPROCESS_RELEVANT_KEYS or (
                    isinstance(k, str) and "medicaid_ltss" in k
                ):
                    needs_copy = True
                    break
            if needs_copy:
                break
            if AGE_VAR in p_data:
                saw_age = True
                if _age_val_has_zero(p_data[AGE_VAR]):
                    needs_copy = True
                    break
            else:
                missing_age = True
        if not needs_copy and saw_age and missing_age:
            needs_copy = True
    if not needs_copy:
        return situation
    out = deepcopy(situation)
    # Break any aliased person-dict references (e.g., people={"a": p, "b": p})
    # so per-person marker writes never mutate another person's dictionary.
    out["people"] = {k: deepcopy(v) for k, v in people.items()}
    out_people = out["people"]
    person_keys = list(out_people.keys())
    out_axes = out.get("axes")
    axes_list = None
    if isinstance(out_axes, (list, tuple)):
        axes_list = [
            [dict(ax) if isinstance(ax, dict) else ax for ax in dim]
            if isinstance(dim, (list, tuple))
            else dim
            for dim in out_axes
        ]

    # 0. Record Batch 9 per-person explicit markers (_ALL_MARKER_MAP, incl. axes)
    #    before redirecting sparse income inputs to their companion variables.
    #    CSRA and its alias remain independent inputs.
    b9_axis_periods = {pk: {vk: set() for vk in _ALL_MARKER_MAP} for pk in person_keys}
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if not isinstance(ax, dict):
                    continue
                ax_n = ax.get("name")
                ax_p = ax.get("period", default_period)
                if ax_n in _ALL_MARKER_MAP and ax_p is not None:
                    ax_idx = ax.get("index", 0)
                    t_keys = []
                    if (
                        isinstance(ax_idx, numbers.Integral)
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        t_keys = [person_keys[int(ax_idx)]]
                    elif isinstance(ax_idx, str) and ax_idx in b9_axis_periods:
                        t_keys = [ax_idx]
                    elif ax_idx is None and person_keys:
                        t_keys = [person_keys[0]]
                    for tk in t_keys:
                        b9_axis_periods[tk][ax_n].add(str(ax_p))
        out["axes"] = axes_list

    def _b9_mark_periods(p_data_m, v_k, m_k, extra_ps):
        if v_k not in p_data_m and not extra_ps:
            return
        cur_m = dict(p_data_m[m_k]) if isinstance(p_data_m.get(m_k), dict) else {}
        raw_v = p_data_m.get(v_k)
        is_yr = v_k in _YEAR_MARKER_VARS
        if isinstance(raw_v, dict):
            for pk_m, pv_m in raw_v.items():
                if pv_m is None:
                    continue
                if is_yr:
                    try:
                        cur_m[str(pe_periods.period(str(pk_m)).this_year)] = True
                    except Exception:
                        cur_m[str(pk_m)[:4]] = True
                else:
                    cur_m[str(pk_m)] = True
        elif raw_v is not None and default_period is not None:
            if is_yr:
                try:
                    cur_m[str(pe_periods.period(str(default_period)).this_year)] = True
                except Exception:
                    cur_m[str(default_period)[:4]] = True
            else:
                cur_m[str(default_period)] = True
        for ep_m in extra_ps:
            if is_yr:
                try:
                    cur_m[str(pe_periods.period(str(ep_m)).this_year)] = True
                except Exception:
                    cur_m[str(ep_m)[:4]] = True
            else:
                cur_m[str(ep_m)] = True
        if cur_m:
            p_data_m[m_k] = cur_m

    for p_key_b9, p_data_b9 in out_people.items():
        if not isinstance(p_data_b9, dict):
            continue
        p_ax_b9 = b9_axis_periods.get(p_key_b9, {})
        for v_k_b9, m_k_b9 in _ALL_MARKER_MAP.items():
            _b9_mark_periods(p_data_b9, v_k_b9, m_k_b9, p_ax_b9.get(v_k_b9, set()))

    # 1. Record explicit input months for medicaid_ltss_medically_needy_expenses
    #    BEFORE carry-forward expansion so VA/PA only deduct explicit months
    #    while WA preserves recurring-expense carry-forward even in mixed batches.
    exp_all_periods = set()
    exp_person_periods = {}
    for pid, p_data in out_people.items():
        if not isinstance(p_data, dict) or MN_EXPENSES_VAR not in p_data:
            continue
        supplied = set()
        for raw_p in _period_dict(p_data[MN_EXPENSES_VAR], default_period):
            supplied.add(_canon_period_str(raw_p))
        exp_person_periods[pid] = supplied
        exp_all_periods.update(supplied)
    if axes_list is not None:
        import operator as _op_exp_ax

        _exp_total_cells = 1
        for _dim_c in axes_list:
            if isinstance(_dim_c, (list, tuple)) and _dim_c:
                _first_ax = _dim_c[0]
                if isinstance(_first_ax, dict):
                    try:
                        _cnt_c = int(_first_ax.get("count", 1))
                        if _cnt_c > 0:
                            _exp_total_cells *= _cnt_c
                    except Exception:
                        pass
        _exp_n_base = len(person_keys)
        _exp_n_tot = _exp_n_base * _exp_total_cells
        for dim in axes_list:
            if not isinstance(dim, (list, tuple)):
                continue
            for ax in dim:
                if isinstance(ax, dict) and ax.get("name") == MN_EXPENSES_VAR:
                    ax_p = ax.get("period") or default_period
                    ax_idx = ax.get("index", 0)
                    if ax_p is not None:
                        try:
                            _idx_i = _op_exp_ax.index(ax_idx)
                        except TypeError:
                            continue
                        if _exp_n_base > 0:
                            # Batch 15/8 R57 P2 #3: Only mark base people here
                            # when the axis index hits every expanded copy of
                            # that base person (0 <= idx < n_base); partial
                            # slices such as negative index=-2 on a 1-point
                            # multidimensional axis are stamped onto the exact
                            # expanded rows in wrapped_expand_axes so unswept
                            # copies never suppress reformed expenses.
                            if 0 <= _idx_i < _exp_n_base:
                                cp = _canon_period_str(ax_p)
                                exp_all_periods.add(cp)
                                exp_person_periods.setdefault(
                                    person_keys[_idx_i], set()
                                ).add(cp)
    if exp_all_periods:
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict):
                continue
            supplied = exp_person_periods.get(pid, set())
            m_dict = (
                dict(p_data[MN_EXPENSES_MARKER_VAR])
                if isinstance(p_data.get(MN_EXPENSES_MARKER_VAR), dict)
                else {}
            )
            for cp in exp_all_periods:
                m_dict[cp] = cp in supplied
            p_data[MN_EXPENSES_MARKER_VAR] = m_dict

    # Record explicit input months for va_medicaid_ltss_prior_period_unpaid_medical_bills
    # so Virginia's 12VAC30-110-1080(2) prior-period unpaid bills never carry forward.
    va_ob_all_periods = set()
    va_ob_person_periods = {}
    for pid, p_data in out_people.items():
        if not isinstance(p_data, dict) or VA_OLD_BILLS_VAR not in p_data:
            continue
        supplied = set()
        for raw_p in _period_dict(p_data[VA_OLD_BILLS_VAR], default_period):
            supplied.add(_canon_period_str(raw_p))
        va_ob_person_periods[pid] = supplied
        va_ob_all_periods.update(supplied)
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if isinstance(ax, dict) and ax.get("name") == VA_OLD_BILLS_VAR:
                    ax_p = ax.get("period") or default_period
                    ax_idx = ax.get("index", 0)
                    if (
                        ax_p is not None
                        and isinstance(ax_idx, (int, np.integer))
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        cp = _canon_period_str(ax_p)
                        va_ob_all_periods.add(cp)
                        va_ob_person_periods.setdefault(
                            person_keys[int(ax_idx)], set()
                        ).add(cp)
    if va_ob_all_periods:
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict):
                continue
            supplied = va_ob_person_periods.get(pid, set())
            ob_dict = (
                dict(p_data[VA_OLD_BILLS_MARKER_VAR])
                if isinstance(p_data.get(VA_OLD_BILLS_MARKER_VAR), dict)
                else {}
            )
            for cp in va_ob_all_periods:
                ob_dict[cp] = cp in supplied
            p_data[VA_OLD_BILLS_MARKER_VAR] = ob_dict

    # Record explicit input months for medicaid_ltss_is_ssi_regularly_attending_student
    # so explicit monthly False overrides the annual is_full_time_student fallback.
    stu_all_periods = set()
    stu_person_periods = {}
    for pid, p_data in out_people.items():
        if not isinstance(p_data, dict) or STUDENT_REG_VAR not in p_data:
            continue
        supplied = set()
        for raw_p in _period_dict(p_data[STUDENT_REG_VAR], default_period):
            supplied.add(_canon_period_str(raw_p))
        stu_person_periods[pid] = supplied
        stu_all_periods.update(supplied)
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if isinstance(ax, dict) and ax.get("name") == STUDENT_REG_VAR:
                    ax_p = ax.get("period") or default_period
                    ax_idx = ax.get("index", 0)
                    if (
                        ax_p is not None
                        and isinstance(ax_idx, (int, np.integer))
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        cp = _canon_period_str(ax_p)
                        stu_all_periods.add(cp)
                        stu_person_periods.setdefault(
                            person_keys[int(ax_idx)], set()
                        ).add(cp)
    if stu_all_periods:
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict):
                continue
            supplied = stu_person_periods.get(pid, set())
            sm_dict = (
                dict(p_data[STUDENT_REG_MARKER_VAR])
                if isinstance(p_data.get(STUDENT_REG_MARKER_VAR), dict)
                else {}
            )
            for cp in stu_all_periods:
                sm_dict[cp] = cp in supplied
            p_data[STUDENT_REG_MARKER_VAR] = sm_dict

    # Record per-person explicit monthly input markers for
    # medicaid_ltss_prior_month_student_exclusion_eligible so one applicant's
    # explicit False never suppresses another applicant's prior-month cap history.
    def _expand_month_periods(raw_p_str):
        cp = _canon_period_str(raw_p_str)
        try:
            po = pe_periods.period(cp)
            if po.unit == pe_periods.YEAR:
                yr = po.start.year
                return [f"{yr}-{m:02d}" for m in range(1, 13)]
        except Exception:
            pass
        return [cp]

    pe_all_periods = set()
    pe_person_periods = {}
    for pid, p_data in out_people.items():
        if not isinstance(p_data, dict) or PRIOR_ELIG_VAR not in p_data:
            continue
        supplied = set()
        for raw_p in _period_dict(p_data[PRIOR_ELIG_VAR], default_period):
            supplied.update(_expand_month_periods(raw_p))
        pe_person_periods[pid] = supplied
        pe_all_periods.update(supplied)
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if isinstance(ax, dict) and ax.get("name") == PRIOR_ELIG_VAR:
                    ax_p = ax.get("period") or default_period
                    ax_idx = ax.get("index", 0)
                    if (
                        ax_p is not None
                        and isinstance(ax_idx, (int, np.integer))
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        exp_ps = _expand_month_periods(ax_p)
                        pe_all_periods.update(exp_ps)
                        pe_person_periods.setdefault(
                            person_keys[int(ax_idx)], set()
                        ).update(exp_ps)
    if pe_all_periods:
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict):
                continue
            supplied = pe_person_periods.get(pid, set())
            pm_dict = (
                dict(p_data[PRIOR_ELIG_MARKER_VAR])
                if isinstance(p_data.get(PRIOR_ELIG_MARKER_VAR), dict)
                else {}
            )
            for cp in pe_all_periods:
                pm_dict[cp] = cp in supplied
            p_data[PRIOR_ELIG_MARKER_VAR] = pm_dict

    # Record per-person annual explicit input markers for age and birth_year so
    # one applicant's explicit age never disables another applicant's birth_year.
    def _to_year_str(raw_p_str):
        try:
            return str(pe_periods.period(_canon_period_str(raw_p_str)).this_year)
        except Exception:
            return _canon_period_str(raw_p_str)

    for src_yr_var, mk_yr_var in (
        (AGE_VAR, AGE_MARKER_VAR),
        (BIRTH_YEAR_VAR, BIRTH_YEAR_MARKER_VAR),
        (ABD_VAR, ABD_MARKER_VAR),
    ):
        yr_all_periods = set()
        yr_person_periods = {}
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict) or src_yr_var not in p_data:
                continue
            supplied = set()
            for raw_p in _period_dict(p_data[src_yr_var], default_period):
                supplied.add(_to_year_str(raw_p))
            yr_person_periods[pid] = supplied
            yr_all_periods.update(supplied)
        if axes_list is not None:
            for dim in axes_list:
                if not isinstance(dim, list):
                    continue
                for ax in dim:
                    if isinstance(ax, dict) and ax.get("name") == src_yr_var:
                        ax_p = ax.get("period") or default_period
                        ax_idx = ax.get("index", 0)
                        if (
                            ax_p is not None
                            and isinstance(ax_idx, (int, np.integer))
                            and not isinstance(ax_idx, bool)
                            and 0 <= int(ax_idx) < len(person_keys)
                        ):
                            ys = _to_year_str(ax_p)
                            yr_all_periods.add(ys)
                            yr_person_periods.setdefault(
                                person_keys[int(ax_idx)], set()
                            ).add(ys)
        if yr_all_periods:
            for pid, p_data in out_people.items():
                if not isinstance(p_data, dict):
                    continue
                supplied = yr_person_periods.get(pid, set())
                ym_dict = (
                    dict(p_data[mk_yr_var])
                    if isinstance(p_data.get(mk_yr_var), dict)
                    else {}
                )
                for ys in yr_all_periods:
                    ym_dict[ys] = ys in supplied
                p_data[mk_yr_var] = ym_dict

    # 2. Preserve per-person carry-forward for monthly LTSS inputs when >= 2
    #    periods exist across people so an unrelated household's later-month
    #    entry does not pad another person with default_value.
    synth_carry = []
    swept_carry_targets = []
    for var_key in CARRY_FORWARD_MONTHLY_VARS + (MN_EXPENSES_VAR,):
        all_p_objs = set()
        per_person_maps = {}
        for pid, p_data in out_people.items():
            if not isinstance(p_data, dict) or var_key not in p_data:
                continue
            p_map = {}
            for raw_p, v in _period_dict(p_data[var_key], default_period).items():
                try:
                    p_obj = pe_periods.period(raw_p)
                    p_map[p_obj] = (raw_p, v)
                    all_p_objs.add(p_obj)
                except Exception:
                    pass
            if p_map:
                per_person_maps[pid] = p_map
        swept_targets = set()
        swept_by_pid = {}
        if axes_list is not None:
            for dim in axes_list:
                if not isinstance(dim, list):
                    continue
                for ax in dim:
                    if isinstance(ax, dict) and ax.get("name") == var_key:
                        ax_p = ax.get("period") or default_period
                        ax_idx = ax.get("index", 0)
                        if (
                            ax_p is not None
                            and isinstance(ax_idx, (int, np.integer))
                            and not isinstance(ax_idx, bool)
                            and 0 <= int(ax_idx) < len(person_keys)
                        ):
                            try:
                                p_obj = pe_periods.period(str(ax_p))
                                all_p_objs.add(p_obj)
                                pid_sw = person_keys[int(ax_idx)]
                                swept_targets.add((pid_sw, p_obj))
                                swept_by_pid.setdefault(pid_sw, set()).add(p_obj)
                            except Exception:
                                pass
        if len(all_p_objs) >= 2:
            sorted_ps = sorted(all_p_objs, key=lambda p: p.start)
            all_pids_for_var = set(per_person_maps.keys()) | set(swept_by_pid.keys())
            for pid in all_pids_for_var:
                p_idx = person_keys.index(pid)
                p_map = per_person_maps.get(pid, {})
                p_swept = swept_by_pid.get(pid, set())
                p_data = out_people[pid]
                raw_v = p_data.get(var_key)
                out_d = _period_dict(raw_v, default_period) if raw_v is not None else {}
                explicit_ps = set(p_map.keys()) | p_swept
                changed = False
                for target_p in sorted_ps:
                    if target_p in p_map or (pid, target_p) in swept_targets:
                        continue
                    earlier = [ep for ep in explicit_ps if ep.start < target_p.start]
                    if earlier:
                        latest_ep = max(earlier, key=lambda ep: ep.start)
                        if latest_ep in p_swept:
                            # Record swept carry-forward target; expand_axes
                            # populates all axis cells for target_p from latest_ep.
                            swept_carry_targets.append(
                                (var_key, p_idx, target_p, latest_ep)
                            )
                            synth_carry.append((var_key, p_idx, target_p, latest_ep))
                        else:
                            _, carry_val = p_map[latest_ep]
                            out_d[str(target_p)] = carry_val
                            p_map[target_p] = (str(target_p), carry_val)
                            synth_carry.append((var_key, p_idx, target_p, latest_ep))
                            changed = True
                if changed:
                    p_data[var_key] = out_d

    # Record synthesized carry-forward positions AND exact-month hospital
    # explicitness into a Holder-backed int bitmask so branch forks, deletions,
    # axes, and dump/restore preserve row provenance without shared side-state.
    synth_bits_by_pid_p = {}
    all_synth_target_ps = set()
    if synth_carry:
        for v_k, p_idx_s, tgt_p, _ in synth_carry:
            bit_v = CARRY_FORWARD_VAR_BITS.get(v_k, 0)
            if bit_v == 0:
                continue
            pid_s = person_keys[p_idx_s]
            p_str_s = str(tgt_p)
            all_synth_target_ps.add(p_str_s)
            synth_bits_by_pid_p.setdefault(pid_s, {})[p_str_s] = (
                synth_bits_by_pid_p.get(pid_s, {}).get(p_str_s, 0) | bit_v
            )
    # Record exact single-month medicaid_ltss_is_hospital_inpatient inputs
    # (including axes) with HOSP_EXPLICIT_BIT so multi-month spans never mask
    # explicit single-month cells across forks, axes, or dump/restore.
    _hosp_exact_ps = set()
    for pid_h, p_data_h in out_people.items():
        if not isinstance(p_data_h, dict):
            continue
        raw_h = p_data_h.get("medicaid_ltss_is_hospital_inpatient")
        if raw_h is None:
            continue
        h_dict = _period_dict(raw_h, default_period)
        for hk_str, h_val in h_dict.items():
            if h_val is None:
                continue
            try:
                hp_obj = pe_periods.period(str(hk_str))
            except Exception:
                continue
            if hp_obj.unit == pe_periods.MONTH and hp_obj.size == 1:
                ps_h = str(hp_obj)
                _hosp_exact_ps.add(ps_h)
                all_synth_target_ps.add(ps_h)
                synth_bits_by_pid_p.setdefault(pid_h, {})[ps_h] = (
                    synth_bits_by_pid_p.get(pid_h, {}).get(ps_h, 0) | HOSP_EXPLICIT_BIT
                )
    # Record medicaid_ltss_setting inputs (single-month AND multi-month spans,
    # including explicit UNKNOWN and axes) with SETTING_EXPLICIT_BIT so
    # dump/restore preserves explicit UNKNOWN overrides against broader spans.
    for pid_st, p_data_st in out_people.items():
        if not isinstance(p_data_st, dict):
            continue
        raw_st = p_data_st.get("medicaid_ltss_setting")
        if raw_st is None:
            continue
        st_dict = _period_dict(raw_st, default_period)
        for sk_str, s_val in st_dict.items():
            if s_val is None:
                continue
            try:
                sp_obj = pe_periods.period(str(sk_str))
            except Exception:
                continue
            ps_st = str(sp_obj)
            _hosp_exact_ps.add(ps_st)
            all_synth_target_ps.add(ps_st)
            synth_bits_by_pid_p.setdefault(pid_st, {})[ps_st] = (
                synth_bits_by_pid_p.get(pid_st, {}).get(ps_st, 0) | SETTING_EXPLICIT_BIT
            )
    if isinstance(axes, (list, tuple)):
        for ax_group_h in axes:
            if not isinstance(ax_group_h, (list, tuple)):
                continue
            for ax_h in ax_group_h:
                if isinstance(ax_h, dict) and ax_h.get("name") in (
                    "medicaid_ltss_is_hospital_inpatient",
                    "medicaid_ltss_setting",
                ):
                    _ax_bit = (
                        HOSP_EXPLICIT_BIT
                        if ax_h.get("name") == "medicaid_ltss_is_hospital_inpatient"
                        else SETTING_EXPLICIT_BIT
                    )
                    try:
                        ax_p_h = pe_periods.period(
                            str(ax_h.get("period") or default_period)
                        )
                    except Exception:
                        ax_p_h = None
                    if ax_p_h is not None and (
                        ax_h.get("name") == "medicaid_ltss_setting"
                        or (ax_p_h.unit == pe_periods.MONTH and ax_p_h.size == 1)
                    ):
                        ax_i_h = int(ax_h.get("index", 0))
                        if 0 <= ax_i_h < len(person_keys):
                            pid_ax = person_keys[ax_i_h]
                            ps_ax = str(ax_p_h)
                            _hosp_exact_ps.add(ps_ax)
                            all_synth_target_ps.add(ps_ax)
                            synth_bits_by_pid_p.setdefault(pid_ax, {})[ps_ax] = (
                                synth_bits_by_pid_p.get(pid_ax, {}).get(ps_ax, 0)
                                | _ax_bit
                            )
    if all_synth_target_ps:
        for pid_s, p_data_s in out_people.items():
            if not isinstance(p_data_s, dict):
                continue
            p_bits = synth_bits_by_pid_p.get(pid_s, {})
            if p_bits or _hosp_exact_ps:
                bm_d = (
                    dict(p_data_s[CARRY_SYNTH_BITMASK_VAR])
                    if isinstance(p_data_s.get(CARRY_SYNTH_BITMASK_VAR), dict)
                    else {}
                )
                for ps_k in all_synth_target_ps:
                    bm_d[ps_k] = int(bm_d.get(ps_k, 0)) | int(p_bits.get(ps_k, 0))
                p_data_s[CARRY_SYNTH_BITMASK_VAR] = bm_d

    meta = _CURRENT_BUILD_META.get()
    if meta is not None:
        meta["base_person_count"] = len(person_keys)
        if synth_carry:
            meta["synth_carry"] = synth_carry
        if swept_carry_targets:
            meta["swept_carry_targets"] = swept_carry_targets

    # 3. Redirect 2026+ per-person medicaid_ltss_countable_income inputs and
    #    direct gross inputs (including direct-gross axes!) into per-person
    #    override variables unless the target variable is reformed AT THAT
    #    PERIOD, then capture float64-minus-float32 precision residuals.
    def _is_reformed_at(var_name, p_str):
        p_obj = None
        if p_str is not None:
            try:
                p_obj = pe_periods.period(_canon_period_str(p_str))
            except Exception:
                p_obj = None
        return _is_var_reformed(tax_benefit_system, var_name, period_obj=p_obj)

    if axes_list is not None:
        axes_rewritten = False
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if not isinstance(ax, dict):
                    continue
                if ax.get("period") is not None:
                    canon_p = _canon_period_str(ax["period"])
                    if canon_p != ax["period"]:
                        ax["period"] = canon_p
                        axes_rewritten = True
                ax_name = ax.get("name")
                ax_p_str = ax.get("period") or default_period
                if ax_name in DIRECT_GROSS_OVERRIDE_MAP and not _is_reformed_at(
                    ax_name, ax_p_str
                ):
                    ax["name"] = DIRECT_GROSS_OVERRIDE_MAP[ax_name]
                    axes_rewritten = True
                elif (
                    ax_name == COUNTABLE_INCOME_VAR
                    and (ax_p_str is None or _is_2026_or_later(ax_p_str))
                    and not _is_reformed_at(ax_name, ax_p_str)
                ):
                    ax["name"] = COUNTABLE_INCOME_OVERRIDE_VAR
                    axes_rewritten = True
        if axes_rewritten:
            out["axes"] = axes_list

    def _merge_redirected_into_ov(p_data_m, ov_var_m, redir_map_m):
        if ov_var_m not in p_data_m:
            p_data_m[ov_var_m] = dict(redir_map_m)
            return
        cur_ov = p_data_m[ov_var_m]
        merged_ov = {}
        if isinstance(cur_ov, dict):
            for ok, ov in cur_ov.items():
                if ov is None:
                    continue
                merged_ov[_canon_period_str(ok)] = ov
        elif cur_ov is not None:
            if default_period is not None:
                merged_ov[_canon_period_str(default_period)] = cur_ov
            else:
                # Without a default period, preserve scalar companion if no other keys exist.
                return
        for rk, rv in redir_map_m.items():
            ck_r = _canon_period_str(rk)
            if ck_r not in merged_ov:
                merged_ov[ck_r] = rv
        p_data_m[ov_var_m] = merged_ov

    sparse_reformed_supplied = {}
    for p_idx, (pid, p_data) in enumerate(out_people.items()):
        if not isinstance(p_data, dict):
            continue
        if COUNTABLE_INCOME_VAR in p_data:
            raw_val = p_data[COUNTABLE_INCOME_VAR]
            if isinstance(raw_val, dict):
                kept = {}
                redirected = {}
                for k, v in raw_val.items():
                    if v is None:
                        continue
                    ck = _canon_period_str(k)
                    if _is_2026_or_later(k) and not _is_reformed_at(
                        COUNTABLE_INCOME_VAR, k
                    ):
                        redirected[ck] = v
                    else:
                        kept[k] = v
                        if _is_reformed_at(COUNTABLE_INCOME_VAR, k):
                            sparse_reformed_supplied.setdefault(
                                (COUNTABLE_INCOME_VAR, ck), set()
                            ).add(p_idx)
                if redirected:
                    if kept:
                        p_data[COUNTABLE_INCOME_VAR] = kept
                    else:
                        p_data.pop(COUNTABLE_INCOME_VAR)
                    _merge_redirected_into_ov(
                        p_data, COUNTABLE_INCOME_OVERRIDE_VAR, redirected
                    )
            elif (
                default_period is None or _is_2026_or_later(default_period)
            ) and not _is_reformed_at(COUNTABLE_INCOME_VAR, default_period):
                p_data.pop(COUNTABLE_INCOME_VAR)
                if raw_val is not None:
                    if COUNTABLE_INCOME_OVERRIDE_VAR not in p_data:
                        p_data[COUNTABLE_INCOME_OVERRIDE_VAR] = raw_val
                    elif default_period is not None:
                        _merge_redirected_into_ov(
                            p_data,
                            COUNTABLE_INCOME_OVERRIDE_VAR,
                            {_canon_period_str(default_period): raw_val},
                        )
            elif (
                raw_val is not None
                and default_period is not None
                and _is_reformed_at(COUNTABLE_INCOME_VAR, default_period)
            ):
                sparse_reformed_supplied.setdefault(
                    (COUNTABLE_INCOME_VAR, _canon_period_str(default_period)), set()
                ).add(p_idx)

        for gross_var, gross_ov_var in DIRECT_GROSS_OVERRIDE_MAP.items():
            if gross_var not in p_data:
                continue
            raw_val = p_data[gross_var]
            if isinstance(raw_val, dict):
                kept_g = {}
                redir_g = {}
                for k, v in raw_val.items():
                    if v is None:
                        continue
                    ck = _canon_period_str(k)
                    if _is_reformed_at(gross_var, k):
                        kept_g[k] = v
                        sparse_reformed_supplied.setdefault((gross_var, ck), set()).add(
                            p_idx
                        )
                    else:
                        redir_g[ck] = v
                if redir_g:
                    if kept_g:
                        p_data[gross_var] = kept_g
                    else:
                        p_data.pop(gross_var)
                    _merge_redirected_into_ov(p_data, gross_ov_var, redir_g)
            elif raw_val is not None and not _is_reformed_at(gross_var, default_period):
                p_data.pop(gross_var)
                if gross_ov_var not in p_data:
                    p_data[gross_ov_var] = raw_val
                elif default_period is not None:
                    _merge_redirected_into_ov(
                        p_data,
                        gross_ov_var,
                        {_canon_period_str(default_period): raw_val},
                    )
            elif (
                raw_val is not None
                and default_period is not None
                and _is_reformed_at(gross_var, default_period)
            ):
                sparse_reformed_supplied.setdefault(
                    (gross_var, _canon_period_str(default_period)), set()
                ).add(p_idx)

        for qit_var in SPARSE_ALWAYS_FORMULA_VARS:
            if qit_var not in p_data:
                continue
            raw_q = p_data[qit_var]
            if isinstance(raw_q, dict):
                for k, v in raw_q.items():
                    if v is not None:
                        sparse_reformed_supplied.setdefault(
                            (qit_var, _canon_period_str(k)), set()
                        ).add(p_idx)
            elif raw_q is not None and default_period is not None:
                sparse_reformed_supplied.setdefault(
                    (qit_var, _canon_period_str(default_period)), set()
                ).add(p_idx)

        for companion in _INCOME_COMPANIONS:
            raw_companion = p_data.get(companion)
            if isinstance(raw_companion, dict):
                p_data[companion] = {
                    _canon_period_str(key): value
                    for key, value in raw_companion.items()
                    if value is not None
                }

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
                    if v is None:
                        continue
                    ck = _canon_period_str(k)
                    r = _scalar_residual(v)
                    if r != 0.0 or ck not in res_dict:
                        res_dict[ck] = r
                if res_dict:
                    p_data[res_name] = res_dict
            elif raw_val is not None:
                r = _scalar_residual(raw_val)
                if r != 0.0:
                    p_data[res_name] = r

    n_base_p = len(person_keys)
    if axes_list is not None:
        for dim in axes_list:
            if not isinstance(dim, list):
                continue
            for ax in dim:
                if isinstance(ax, dict):
                    ax_n = ax.get("name")
                    ax_p = ax.get("period") or default_period
                    ax_i = ax.get("index", 0)
                    if (
                        ax_n
                        in (
                            COUNTABLE_INCOME_VAR,
                            *DIRECT_GROSS_OVERRIDE_MAP,
                            *SPARSE_ALWAYS_FORMULA_VARS,
                        )
                        and ax_p is not None
                        and isinstance(ax_i, int)
                        and 0 <= ax_i < n_base_p
                        and (
                            ax_n in SPARSE_ALWAYS_FORMULA_VARS
                            or _is_reformed_at(ax_n, ax_p)
                        )
                    ):
                        sparse_reformed_supplied.setdefault(
                            (ax_n, _canon_period_str(ax_p)), set()
                        ).add(ax_i)
    if sparse_reformed_supplied:
        for (v_k, p_k), idxs in sparse_reformed_supplied.items():
            if 0 < len(idxs) < n_base_p:
                mk_var = SPARSE_EXPLICIT_MARKER_MAP.get(v_k)
                if mk_var is not None:
                    for p_i, pid in enumerate(person_keys):
                        p_data = out_people.get(pid)
                        if not isinstance(p_data, dict):
                            continue
                        existing_mk = p_data.get(mk_var)
                        mk_dict = (
                            dict(existing_mk) if isinstance(existing_mk, dict) else {}
                        )
                        mk_dict[p_k] = p_i in idxs
                        p_data[mk_var] = mk_dict
    return out


def _evict_fast_cache(sim, dep_name, period_obj=None):
    fc = getattr(sim, "_fast_cache", None)
    if not isinstance(fc, dict) or not fc:
        return
    to_del = []
    for k in fc:
        if isinstance(k, tuple) and len(k) >= 2 and k[0] == dep_name:
            if period_obj is None or k[1] == period_obj:
                to_del.append(k)
    for k in to_del:
        fc.pop(k, None)


def _holder_known_periods(dep_h, branch_name="default"):
    if hasattr(dep_h, "get_known_periods"):
        try:
            return list(dep_h.get_known_periods(branch_name=branch_name))
        except TypeError:
            try:
                return list(dep_h.get_known_periods())
            except Exception:
                pass
        except Exception:
            pass
    arrays_dict = getattr(dep_h, "_array_by_period", None)
    if isinstance(arrays_dict, dict):
        return list(arrays_dict.keys())
    return []


def _invalidate_ltss_dependents(
    sim, period_obj, branch_name="default", trigger_var=None
):
    min_start = None
    explicit_periods = set()
    if period_obj is not None:
        if getattr(period_obj, "unit", None) == pe_periods.MONTH:
            for rel in range(-5, 6):
                explicit_periods.add(period_obj.offset(rel, "month"))
            min_start = min(
                period_obj.offset(-5, "month").start,
                period_obj.this_year.start,
            )
        elif getattr(period_obj, "unit", None) == pe_periods.YEAR:
            yr = period_obj.start.year
            for m in range(1, 13):
                explicit_periods.add(pe_periods.period(f"{yr}-{m:02d}"))
            min_start = pe_periods.period(f"{yr - 1}-08").start
        else:
            explicit_periods.add(period_obj)

    inv_tok = _IN_INVALIDATION.set(True)
    try:
        target_branches = [branch_name]
        dep_holders = []
        dep_inputs_by_var = {}
        for pop in getattr(sim, "populations", {}).values():
            holders = getattr(pop, "_holders", None)
            if not isinstance(holders, dict):
                continue
            for v_name, dep_h in list(holders.items()):
                if (
                    v_name == trigger_var
                    or v_name.endswith("_precision_residual")
                    or v_name.endswith("_explicit_marker")
                    or v_name.endswith("_override")
                ):
                    continue
                mem_st = getattr(dep_h, "_memory_storage", None)
                disk_st = getattr(dep_h, "_disk_storage", None)
                has_mem = bool(getattr(mem_st, "_arrays", None))
                has_disk = bool(
                    getattr(disk_st, "_files", None) or getattr(disk_st, "_data", None)
                )
                if not has_mem and not has_disk:
                    continue
                dep_holders.append((v_name, dep_h))

        def _delete_exact_period_only(dep_h_obj, p_del_obj, vb_name, dep_inputs_set):
            # Never call Holder.delete_arrays or Storage.delete on a containing
            # period (e.g. a cached annual sum) that encloses genuine sub-period
            # user inputs (monthly reports), because Core's delete() uses
            # period.contains(...) and sweeps all contained periods.
            enclosed_inputs = [
                inp_p
                for inp_p in dep_inputs_set
                if getattr(p_del_obj, "start", None) is not None
                and getattr(p_del_obj, "stop", None) is not None
                and getattr(inp_p, "start", None) is not None
                and getattr(inp_p, "stop", None) is not None
                and p_del_obj.start <= inp_p.start
                and inp_p.stop <= p_del_obj.stop
            ]
            contains_input = bool(enclosed_inputs)
            disk_st = getattr(dep_h_obj, "_disk_storage", None)
            if not contains_input and (disk_st is None or hasattr(disk_st, "delete")):
                dep_h_obj.delete_arrays(p_del_obj, branch_name=vb_name)
                return
            exact_key = f"{vb_name}:{p_del_obj}"
            mem = getattr(dep_h_obj, "_memory_storage", None)
            mem_dropped = False
            if mem is not None and isinstance(getattr(mem, "_arrays", None), dict):
                if exact_key in mem._arrays:
                    mem._arrays.pop(exact_key, None)
                    mem_dropped = True
                # If an enclosed sub-period user input on disk is shadowed by a
                # non-user-input memory cache array, clear the shadowing memory
                # slot so the disk user input is restored (matches Core sweep).
                stores_ui = getattr(dep_h_obj, "_stores_user_input", None)
                if callable(stores_ui) and disk_st is not None:
                    for inp_p in enclosed_inputs:
                        if (
                            disk_st.has(inp_p, vb_name)
                            and stores_ui(inp_p, vb_name, storage_name="disk")
                            and not stores_ui(inp_p, vb_name, storage_name="memory")
                        ):
                            sub_key = f"{vb_name}:{inp_p}"
                            if sub_key in mem._arrays:
                                mem._arrays.pop(sub_key, None)
                                mem_dropped = True
                if mem_dropped:
                    for fn_name in (
                        "_stop_sharing_dropped_keys",
                        "_unmark_dropped_keys",
                        "_forget_dropped_numbers",
                    ):
                        fn = getattr(mem, fn_name, None)
                        if callable(fn):
                            try:
                                fn()
                            except Exception:
                                pass
            disk = getattr(dep_h_obj, "_disk_storage", None)
            if disk is not None and hasattr(disk, "has"):
                if disk.has(p_del_obj, vb_name):
                    # Pop ONLY the exact containing period from OnDiskStorage._files
                    # without calling disk.delete() (which sweeps contained monthly
                    # inputs and would risk data loss on ENOSPC during rewrite).
                    disk_files = getattr(disk, "_files", None)
                    exact_disk_key = f"{vb_name}_{p_del_obj}"
                    if isinstance(disk_files, dict) and exact_disk_key in disk_files:
                        disk_files.pop(exact_disk_key, None)
                        fn_forget = getattr(disk, "_forget_dropped_keys", None)
                        if callable(fn_forget):
                            fn_forget()
                    elif hasattr(disk, "delete"):
                        saved = {}
                        for inp_p in dep_inputs_set:
                            if (
                                p_del_obj.start <= inp_p.start
                                and inp_p.stop <= p_del_obj.stop
                                and disk.has(inp_p, vb_name)
                            ):
                                arr_d = disk.get(inp_p, vb_name)
                                if arr_d is not None:
                                    saved[inp_p] = arr_d.copy()
                        disk.delete(p_del_obj, vb_name)
                        for inp_p, arr_d in saved.items():
                            disk.put(arr_d, inp_p, vb_name, derived=False)

        for dep, dep_h in dep_holders:
            is_eternal_dep = (
                getattr(dep_h.variable, "definition_period", None)
                == pe_periods.ETERNITY
            )
            for vb in target_branches:
                known_ps = _holder_known_periods(dep_h, vb)
                if not known_ps:
                    continue
                dep_inputs = set(dep_h.get_input_periods(branch_name=vb))
                if dep_inputs:
                    dep_inputs_by_var[dep] = dep_inputs
                # Calling delete_arrays on an ETERNITY variable with any period
                # clears its ETERNITY input in Core; skip eternal input holders.
                if is_eternal_dep and dep_inputs:
                    continue
                if period_obj is None:
                    if not dep_inputs:
                        dep_h.delete_arrays(None, branch_name=vb)
                        continue
                    for p_del in set(known_ps):
                        if p_del not in dep_inputs:
                            _delete_exact_period_only(dep_h, p_del, vb, dep_inputs)
                    continue
                periods_to_clear = set()
                for stored_p in known_ps:
                    if (
                        min_start is None
                        or getattr(stored_p, "start", None) is None
                        or stored_p in explicit_periods
                        or stored_p.start >= min_start
                    ):
                        periods_to_clear.add(stored_p)
                for p_del in periods_to_clear:
                    if p_del not in dep_inputs:
                        _delete_exact_period_only(dep_h, p_del, vb, dep_inputs)

        fc = getattr(sim, "_fast_cache", None)
        if isinstance(fc, dict) and fc:
            for k in list(fc.keys()):
                if not (isinstance(k, tuple) and len(k) >= 2):
                    continue
                dep_k, kp = k[0], k[1]
                if (
                    dep_k == trigger_var
                    or not isinstance(dep_k, str)
                    or dep_k.endswith("_precision_residual")
                    or dep_k.endswith("_explicit_marker")
                    or dep_k.endswith("_override")
                ):
                    continue
                dep_in = dep_inputs_by_var.get(dep_k)
                if dep_in and kp in dep_in:
                    continue
                if (
                    period_obj is None
                    or kp in explicit_periods
                    or min_start is None
                    or getattr(kp, "start", None) is None
                    or kp.start >= min_start
                ):
                    fc.pop(k, None)
    finally:
        _IN_INVALIDATION.reset(inv_tok)


def install_ltss_mn_input_hooks():
    """Capture exact float64 residuals (inputs & N-point axes) and invalidate caches.

    A source write through a holder of one simulation, the writer, stores
    its income companion and precision residual in the writer's holders,
    under the branch the write names. The companion helpers read three
    things for it, each from one place:

    - What the write replaces or keeps: the stored companion and residual
      rows, their input periods, and which rows are explicit. These come
      from the writer's holders and records, under the named branch's key
      and then its own ancestors' keys (``_lookup_order``), never the key
      of a descendant through whose holder the branch was named.
    - What Core calculates for the branch, which the explicit rows of an
      ignored (ended) residual keep (``_core_value``). This comes wholly
      from the simulation Core calculates for that branch
      (``_branch_simulation``): the writer when the branch is its own or
      the writer is the root, else the writer's nearest ancestor of that
      name. That simulation's own holder, system and ``calculate`` give
      the value stored for the period or, where none is stored and the
      variable has no formula for the period, Core's fallback: the latest
      earlier input uprated, or the latest input carried over, else the
      default, masked by ``defined_for``. A residual the writer itself
      stored under an ancestor's key is not read here, as Core's
      ``calculate`` on the ancestor does not read it. The writer stands in
      when no ancestor has the branch's name, and where the ancestor
      cannot give the writer's rows.
    - What the write stores: which companion a source fills, and whether
      its residual is live or ignored. The writer's system decides these.

    A cold write and a warm write therefore store the same values, a replay
    compares against what Core would read, and a named branch never
    resolves its fallback through a descendant.

    Limit: when a write through a descendant names an ancestor, the kept
    companion rows come from the descendant's copy of the ancestor's keys
    and the residual from the ancestor's own storage. If the ancestor
    stored either after the descendant branched, the stored pair can
    differ from what either simulation calculates. Only a reform that ends
    the residual reaches this path.
    """
    build_from_entities = SimulationBuilder.build_from_entities
    if not getattr(build_from_entities, "_tracks_ltss_mn_builder_load", False):

        @wraps(build_from_entities)
        def wrapped_build_from_entities(self, *args, **kwargs):
            load_tok = _IN_BUILDER_LOAD.set(True)
            meta = {}
            meta_tok = _CURRENT_BUILD_META.set(meta)
            try:
                sim = build_from_entities(self, *args, **kwargs)
                raw_ent_in = (
                    args[1]
                    if len(args) >= 2 and isinstance(args[1], dict)
                    else kwargs.get("input_dict")
                )
                if isinstance(raw_ent_in, dict):
                    sim._ltss_builder_input = raw_ent_in
                if getattr(self, "default_period", None) is not None:
                    sim._ltss_builder_default_period = self.default_period
                if meta.get("base_person_count") is not None:
                    sim._ltss_base_person_count = int(meta["base_person_count"])
                if meta.get("synth_carry"):
                    sim._ltss_synth_local = list(meta["synth_carry"])
                if meta.get("sparse_reformed_masks"):
                    sim._ltss_sparse_reformed_masks = dict(
                        meta["sparse_reformed_masks"]
                    )
                return sim
            finally:
                _IN_BUILDER_LOAD.reset(load_tok)
                _CURRENT_BUILD_META.reset(meta_tok)

        wrapped_build_from_entities._tracks_ltss_mn_builder_load = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    expand_axes = SimulationBuilder.expand_axes
    if not getattr(expand_axes, "_captures_ltss_mn_axis_precision", False):

        @wraps(expand_axes)
        def wrapped_expand_axes(self, *args, **kwargs):
            result = expand_axes(self, *args, **kwargs)
            if not getattr(self, "axes", None):
                return result
            axes_counts = [
                parallel_axes[0]["count"]
                for parallel_axes in self.axes
                if parallel_axes
            ]
            if not axes_counts:
                return result
            cell_count = int(np.prod(axes_counts))
            meta = _CURRENT_BUILD_META.get() or {}
            swept_targets = meta.get("swept_carry_targets", ())

            def _apply_axis_precision_and_carry(
                ax_name, res_name, ax_idx, ax_p, step, vals64, total_cells
            ):
                import operator as _op_ap

                try:
                    ax_idx = _op_ap.index(ax_idx)
                except TypeError:
                    pass
                if np.ndim(vals64) == 0:
                    _v64_s = float(vals64)
                    _v32_s = np.float32(_v64_s)
                    res_vals = np.float32(_v64_s - float(_v32_s))
                    vals32_s = _v32_s
                else:
                    res_vals = (
                        vals64 - vals64.astype(np.float32).astype(np.float64)
                    ).astype(np.float32)
                    vals32_s = vals64.astype(np.float32)
                if res_name is not None and res_name in self.variable_entities:
                    res_arr = self.get_input(res_name, ax_p)
                    if res_arr is None:
                        res_arr = np.zeros(total_cells * step, dtype=np.float32)
                    elif res_arr.size == step:
                        res_arr = np.tile(res_arr, total_cells).astype(np.float32)
                    else:
                        res_arr = np.array(res_arr, dtype=np.float32, copy=True)
                    res_arr[ax_idx::step] = res_vals
                    self.input_buffer[res_name][ax_p] = res_arr
                if (
                    ax_name == MN_EXPENSES_VAR
                    and MN_EXPENSES_MARKER_VAR in self.variable_entities
                ):
                    mk_arr = self.get_input(MN_EXPENSES_MARKER_VAR, ax_p)
                    if mk_arr is None:
                        mk_arr = np.zeros(total_cells * step, dtype=bool)
                    elif mk_arr.size == step:
                        mk_arr = np.tile(mk_arr, total_cells).astype(bool)
                    else:
                        mk_arr = np.array(mk_arr, dtype=bool, copy=True)
                    mk_arr[ax_idx::step] = True
                    self.input_buffer[MN_EXPENSES_MARKER_VAR][ax_p] = mk_arr
                if swept_targets:
                    try:
                        ax_p_obj = pe_periods.period(ax_p)
                    except Exception:
                        ax_p_obj = None
                    if ax_p_obj is not None:
                        vals32 = vals32_s
                        for t_var, t_idx, t_target, t_src in swept_targets:
                            if (
                                t_var == ax_name
                                and t_idx == ax_idx
                                and t_src == ax_p_obj
                            ):
                                tp_str = str(t_target)
                                cur_v = self.get_input(ax_name, tp_str)
                                if cur_v is None:
                                    v_arr = np.zeros(
                                        total_cells * step, dtype=np.float32
                                    )
                                elif cur_v.size == step:
                                    v_arr = np.tile(cur_v, total_cells).astype(
                                        np.float32
                                    )
                                else:
                                    v_arr = np.array(cur_v, dtype=np.float32, copy=True)
                                v_arr[ax_idx::step] = vals32
                                self.input_buffer[ax_name][tp_str] = v_arr
                                if (
                                    res_name is not None
                                    and res_name in self.variable_entities
                                ):
                                    cur_r = self.get_input(res_name, tp_str)
                                    if cur_r is None:
                                        r_arr = np.zeros(
                                            total_cells * step, dtype=np.float32
                                        )
                                    elif cur_r.size == step:
                                        r_arr = np.tile(cur_r, total_cells).astype(
                                            np.float32
                                        )
                                    else:
                                        r_arr = np.array(
                                            cur_r, dtype=np.float32, copy=True
                                        )
                                    r_arr[ax_idx::step] = res_vals
                                    self.input_buffer[res_name][tp_str] = r_arr

            if len(self.axes) == 1 and len(self.axes[0]):
                parallel_axes = self.axes[0]
                axis_count = parallel_axes[0]["count"]
                for axis in parallel_axes:
                    ax_name = axis.get("name")
                    res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                    if res_name is None and ax_name not in CARRY_FORWARD_MONTHLY_VARS:
                        continue
                    ax_entity = self.get_variable_entity(ax_name)
                    step = self.entity_counts[ax_entity.plural]
                    ax_idx = axis.get("index", 0)
                    ax_p = _canon_period_str(axis.get("period") or self.default_period)
                    if axis_count == 1:
                        vals64 = np.float64(float(axis["min"]))
                    else:
                        vals64 = np.linspace(
                            float(axis["min"]),
                            float(axis["max"]),
                            num=axis_count,
                            dtype=np.float64,
                        )
                    _apply_axis_precision_and_carry(
                        ax_name, res_name, ax_idx, ax_p, step, vals64, axis_count
                    )
            elif any(
                axis.get("name") in PRECISION_RESIDUAL_MAP
                or axis.get("name") in CARRY_FORWARD_MONTHLY_VARS
                for parallel_axes in self.axes
                if parallel_axes
                for axis in parallel_axes
            ):
                axes_linspaces = [
                    np.linspace(0, c - 1, num=c, dtype=np.float64) for c in axes_counts
                ]
                axes_meshes = np.meshgrid(*axes_linspaces)
                for parallel_axes, mesh in zip(self.axes, axes_meshes):
                    if not parallel_axes:
                        continue
                    axis_count = parallel_axes[0]["count"]
                    for axis in parallel_axes:
                        ax_name = axis.get("name")
                        res_name = PRECISION_RESIDUAL_MAP.get(ax_name)
                        if (
                            res_name is None
                            and ax_name not in CARRY_FORWARD_MONTHLY_VARS
                        ):
                            continue
                        ax_entity = self.get_variable_entity(ax_name)
                        step = self.entity_counts[ax_entity.plural]
                        ax_idx = axis.get("index", 0)
                        ax_p = _canon_period_str(
                            axis.get("period") or self.default_period
                        )
                        if axis_count == 1:
                            vals64 = np.float64(float(axis["min"]))
                        else:
                            vals64 = float(axis["min"]) + mesh.reshape(cell_count) * (
                                float(axis["max"]) - float(axis["min"])
                            ) / float(axis_count - 1)
                        _apply_axis_precision_and_carry(
                            ax_name, res_name, ax_idx, ax_p, step, vals64, cell_count
                        )
            return result

        wrapped_expand_axes._captures_ltss_mn_axis_precision = True
        SimulationBuilder.expand_axes = wrapped_expand_axes

    set_input = Holder.set_input
    if getattr(set_input, "_captures_ltss_mn_precision", False):
        return

    def _get_holder_array(h, p_obj, b_name):
        try:
            return h.get_array(p_obj, branch_name=b_name)
        except TypeError:
            return h.get_array(p_obj)

    def _resolve_root_sim(sim_obj):
        cur = sim_obj
        seen = set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            if hasattr(cur, "_ltss_synthesized_carry_forward"):
                return cur
            parent = getattr(cur, "parent_branch", None)
            if parent is None:
                parent = getattr(cur, "default_branch", None)
            if parent is None:
                break
            cur = parent
        return sim_obj

    def _builder_companion_mask(sim, variable_name, period):
        count = sim.populations["person"].count
        situation = getattr(sim, "_ltss_builder_input", None) or getattr(
            sim, "situation_input", None
        )
        people = situation.get("people") if isinstance(situation, dict) else None
        if not isinstance(people, dict) or not people or count % len(people):
            return np.zeros(count, dtype=bool)
        default_period = (
            getattr(sim, "_ltss_builder_default_period", None)
            or getattr(sim, "default_input_period", None)
            or getattr(sim, "default_period", None)
        )
        period_key = str(period)
        default_matches = _canon_period_str(default_period) == period_key
        base_mask = np.zeros(len(people), dtype=bool)
        for index, inputs in enumerate(people.values()):
            if not isinstance(inputs, dict):
                continue
            value = inputs.get(variable_name)
            if isinstance(value, dict):
                base_mask[index] = any(
                    item is not None and _canon_period_str(key) == period_key
                    for key, item in value.items()
                )
            else:
                base_mask[index] = value is not None and default_matches

        for dimension in situation.get("axes") or ():
            for axis in dimension:
                if axis.get("name") != variable_name:
                    continue
                index = axis.get("index", 0)
                if (
                    0 <= index < len(base_mask)
                    and _canon_period_str(axis.get("period") or default_period)
                    == period_key
                ):
                    base_mask[index] = True
        return np.tile(base_mask, count // len(base_mask))

    # The companion helpers read each value from one place;
    # ``install_ltss_mn_input_hooks``'s docstring states where.

    def _lookup_order(holder, branch):
        """The branches whose stored values Core reads for ``branch``, in
        order, within ``holder``'s storage: ``branch``, its own
        ``parent_branch`` ancestors, then ``default``. Core's
        ``holder._readable_branches(branch)`` walks the ancestors of the
        holder's own simulation instead, so through a holder reached from a
        descendant of ``branch`` it would resolve ``branch``'s fallback
        through that descendant. A name outside the holder's lineage keeps
        Core's order."""
        simulation = getattr(holder, "simulation", None)
        lineage = holder._readable_branches(
            getattr(simulation, "branch_name", "default")
        )
        if branch in lineage:
            return lineage[lineage.index(branch) :]
        return holder._readable_branches(branch)

    def _storing_branch(holder, period, branch):
        """``holder._branch_storing(period, branch)`` along ``_lookup_order``."""
        for name in _lookup_order(holder, branch):
            if holder._stores(period, name):
                return name
        return None

    def _read_stored(holder, period, branch):
        """``holder.get_array(period, branch)`` along ``_lookup_order``."""
        if holder.variable.is_neutralized:
            return holder.default_array()
        name = _storing_branch(holder, period, branch)
        if name is None:
            return None
        return holder._get_array_from_storage(period, name)

    def _input_periods(holder, branch):
        """``holder.get_input_periods(branch)`` along ``_lookup_order``: the
        periods whose value read first (branch before ancestors, memory
        before disk) is an input rather than a calculated value."""
        order = _lookup_order(holder, branch)
        if order == holder._readable_branches(branch):
            return holder.get_input_periods(branch_name=branch)
        rank = {name: index for index, name in enumerate(order)}
        storages = [holder._memory_storage]
        if holder._disk_storage is not None:
            storages.append(holder._disk_storage)
        read = {}
        for position, storage in enumerate(storages):
            for stored_branch, known in storage.get_known_branch_periods():
                if stored_branch not in rank:
                    continue
                key = (rank[stored_branch], position)
                if known not in read or key < read[known][0]:
                    read[known] = (key, storage, stored_branch)
        return [
            known
            for known, (_, storage, stored_branch) in read.items()
            if not storage.is_derived(known, stored_branch)
        ]

    def _branch_simulation(sim, holder, branch):
        """The simulation whose own ``calculate`` gives ``branch``'s value
        of ``holder``'s variable, for ``holder``, a holder of ``sim``:
        ``sim`` when ``branch`` is its own name or ``sim`` is the root,
        else the nearest of its ``parent_branch`` ancestors named
        ``branch``, the branch whose keys ``_lookup_order`` reads first.

        ``sim`` stands in when no ancestor has that name, as
        ``_lookup_order`` keeps Core's order for it, and when the ancestor
        cannot give ``holder``'s rows: its system lacks the variable, or
        its population of the variable's entity has a different size from
        ``holder``'s, as for a branch subsampled to a different size after
        branching, which keeps its full-size ``parent_branch``. A subsample
        of the same size passes this check, though its rows can be other
        people."""
        own = getattr(sim, "branch_name", "default")
        if branch == own or own == "default":
            return sim
        seen = {id(sim)}
        current = getattr(sim, "parent_branch", None)
        while current is not None and id(current) not in seen:
            if getattr(current, "branch_name", "default") == branch:
                name = holder.variable.name
                if (
                    name in current.tax_benefit_system.variables
                    and current.get_variable_population(name).count
                    == holder.population.count
                ):
                    return current
                return sim
            seen.add(id(current))
            current = getattr(current, "parent_branch", None)
        return sim

    def _core_value(sim, holder, period, branch):
        """What ``Simulation.calculate`` returns for ``holder``'s variable
        at ``period`` on ``branch``, read without calculating or storing
        the variable; None where Core would run a formula.

        Every read is made on the simulation Core calculates for
        ``branch``, ``_branch_simulation(sim, holder, branch)``. Where that
        is an ancestor of ``sim`` (a write through a descendant's holder
        that names the ancestor), the reads use the ancestor's own holder
        of the variable, not ``holder``: the descendant's copy of the
        ancestor's keys lacks what the ancestor stored after the
        descendant branched, and the descendant's own inputs (its
        ``is_blind``, say) would decide applicability that Core decides on
        the ancestor. From that simulation come:

        - the variable definition, from its holder;
        - the abolition, uprating and carry-over settings, from its system;
        - the stored values and input periods, from its holder along
          ``_lookup_order``, which for its own name is Core's order;
        - the ``defined_for`` mask, from its own ``calculate``, which
          caches the mask's values there as Core's would. A read-only
          ancestor still calculates (``Simulation.make_read_only``); it
          raises only where any calculation there would, after a change to
          its parameters.

        As in Core 3.40's ``_calculate``: a neutralized or abolished
        variable reads its default; a stored value is returned as stored;
        otherwise Core uprates the latest earlier input at the variable's
        definition period (``uprating``), or else carries over the latest
        input that starts no later than ``period`` (auto-carry-over), or
        else uses the default, and then applies the ``defined_for`` mask.
        """
        from policyengine_us.system import (
            _core_latest_input_key,
            _core_uprating_factor,
        )

        branch_sim = _branch_simulation(sim, holder, branch)
        if branch_sim is not sim:
            sim = branch_sim
            holder = branch_sim.get_holder(holder.variable.name)
        variable = holder.variable
        system = sim.tax_benefit_system
        if variable.is_neutralized:
            return holder.default_array()
        stored = _read_stored(holder, period, branch)
        if stored is not None:
            if ltss_is_abolished(variable, period, system.parameters, exact_input=True):
                return holder.default_array()
            return stored
        if ltss_is_abolished(variable, period, system.parameters):
            return holder.default_array()
        if variable.get_formula(period) is not None:
            return None
        definition_period = variable.definition_period

        def latest(candidates):
            return max(
                candidates,
                key=lambda known: _core_latest_input_key(known, definition_period),
            )

        inputs = [
            known
            for known in _input_periods(holder, branch)
            if known.start <= period.start
        ]
        earlier = (
            [
                known
                for known in inputs
                if known.unit == definition_period and known.start < period.start
            ]
            if variable.uprating is not None
            else []
        )
        value = None
        if earlier:
            source = latest(earlier)
            value = _read_stored(holder, source, branch) * _core_uprating_factor(
                system.parameters, variable.uprating, source.start, period.start
            )
        elif (
            inputs
            and variable.calculate_output is None
            and getattr(system, "auto_carry_over_input_variables", False)
        ):
            value = _read_stored(holder, latest(inputs), branch)
        if value is None:
            value = holder.default_array()
        if variable.defined_for is not None:
            mask = (
                sim.calculate(variable.defined_for, period, map_to=variable.entity.key)
                > 0
            )
            value = np.where(mask, value, variable.default_value)
        value = np.asarray(value)
        if value.dtype != variable.dtype:
            value = value.astype(variable.dtype)
        return value

    def _explicit_companion_mask(sim, holder, period, branch):
        if period in _input_periods(holder, branch):
            stored_branch = _storing_branch(holder, period, branch)
            masks = getattr(sim, "_ltss_explicit_companion_override_masks", {})
            variable_name = holder.variable.name
            recorded = masks.get((variable_name, period, stored_branch))
            if recorded is not None:
                return recorded
            if stored_branch == "default":
                return _builder_companion_mask(sim, variable_name, period)
        return np.zeros(sim.populations["person"].count, dtype=bool)

    def _record_companion_mask(sim, variable_name, period, branch, mask):
        masks = sim.__dict__.setdefault("_ltss_explicit_companion_override_masks", {})
        masks[(variable_name, period, branch)] = mask

    def _synthesized_companion(sim, var_name, period):
        """The companion that a write to source ``var_name`` fills, or None."""
        companion = _INCOME_COMPANION_BY_SOURCE.get(var_name)
        if (
            companion in sim.tax_benefit_system.variables
            and (var_name != COUNTABLE_INCOME_VAR or _is_2026_or_later(period))
            and not _is_var_reformed(
                sim.tax_benefit_system, var_name, period_obj=period
            )
        ):
            return companion
        return None

    def _synthesized_precision(sim, companion, period):
        """The holder of the precision residual a source write stores with
        ``companion``, or None when the variable is absent or
        ``_is_ignored_ltss_set_input`` holds for it at ``period``
        (neutralized, deleted, or ended before ``period``)."""
        from policyengine_us.system import _is_ignored_ltss_set_input

        precision_name = PRECISION_RESIDUAL_MAP[companion]
        if precision_name not in sim.tax_benefit_system.variables or (
            _is_ignored_ltss_set_input(sim, precision_name, period)
        ):
            return None
        return sim.get_holder(precision_name)

    def _stored_input(holder, period, branch):
        """The value ``branch`` reads for ``period`` from ``holder`` (along
        ``_lookup_order``) when the branch storing it holds it as an input,
        else None (nothing stored, or a calculated value such as a cached
        formula result)."""
        stored_on = _storing_branch(holder, period, branch)
        if stored_on is None or not holder._is_input(period, stored_on):
            return None
        return holder._get_array_from_storage(period, stored_on)

    def _ignored_precision_write(sim, companion, period, branch, explicit):
        """The (holder, values) a source write on ``branch`` stores for the
        precision residual of ``companion`` when ``_is_ignored_ltss_set_input``
        holds for that residual at ``period`` and it is not neutralized, or
        None when there is nothing to store.

        The values are the residual's default in the rows not in
        ``explicit`` and, in the explicit rows, what Core's ``calculate``
        returns for ``branch`` now (``_core_value``, on the simulation Core
        calculates for ``branch``: its stored value, else Core's uprated or
        carried input masked by ``defined_for``, else the default). Nothing
        is stored when ``sim``'s holder already stores these values under
        ``branch`` as an input. Core returns a stored input as stored,
        ahead of its mask and carry, so the explicit rows keep what Core
        calculates there, and a write made before or after the residual is
        calculated stores the same values. Without it, rows not in
        ``explicit`` could read cents from the branch's own input, an
        ancestor's, or an earlier month's input that Core carries over.

        The writer, ``sim``, decides the rest: the gate (whether its system
        ignores the residual), the ``explicit`` rows, and the holder the
        values go into. The gate stays with the writer because the writer's
        wrapper uses the same gate to choose between this path and storing
        a live residual (``_synthesized_precision``); read from another
        system, it could skip both and leave a stale residual. Where the
        branch stores nothing for ``period`` and its system still has a
        formula for the residual then, ``_core_value`` gives None and the
        explicit rows store the default."""
        from policyengine_us.system import _is_ignored_ltss_set_input

        precision_name = PRECISION_RESIDUAL_MAP[companion]
        if precision_name not in sim.tax_benefit_system.variables or not (
            _is_ignored_ltss_set_input(sim, precision_name, period)
        ):
            return None
        precision = sim.get_holder(precision_name)
        if precision.variable.is_neutralized:
            return None
        default = precision.variable.default_value
        current = _core_value(sim, precision, period, branch)
        kept = np.where(explicit, default if current is None else current, default)
        if precision._is_input(period, branch) and np.array_equal(
            precision._get_array_from_storage(period, branch), kept
        ):
            return None
        return precision, kept

    def _clear_ignored_precision(sim, companion, period, branch, explicit):
        """Store what ``_ignored_precision_write`` gives, if anything."""
        write = _ignored_precision_write(sim, companion, period, branch, explicit)
        if write is not None:
            precision, kept = write
            set_input(precision, period, kept, branch)

    def _companion_matches_source(sim, companion, period, branch, values, residual):
        """Whether every companion row that is not explicit holds ``values``
        and, where a source write stores one, the precision ``residual``.
        A precision residual with no stored input compares as its default.
        Where the write would instead clear an ignored residual, it matches
        only when ``_ignored_precision_write`` has nothing to store."""
        override = sim.get_holder(companion)
        if override.variable.is_neutralized:
            return True
        explicit = _explicit_companion_mask(sim, override, period, branch)
        if np.all(explicit):
            return True
        if period not in _input_periods(override, branch):
            return False
        current = _read_stored(override, period, branch)
        if current is None:
            return False
        synthesized = np.asarray(values).astype(np.float32)
        if not np.all(explicit | (np.asarray(current) == synthesized)):
            return False
        if residual is None:
            return True
        precision = _synthesized_precision(sim, companion, period)
        if precision is None:
            return (
                _ignored_precision_write(sim, companion, period, branch, explicit)
                is None
            )
        stored = _stored_input(precision, period, branch)
        if stored is None:
            stored = precision.variable.default_value
        return bool(np.all(explicit | (np.asarray(stored) == residual)))

    _WATCHED_SET_INPUT_VARS = frozenset(
        set(PRECISION_RESIDUAL_MAP)
        | set(CARRY_FORWARD_VAR_BITS)
        | set(SPARSE_EXPLICIT_MARKER_MAP)
        | set(DIRECT_GROSS_OVERRIDE_MAP)
        | set(_ALL_MARKER_MAP)
        | {
            COUNTABLE_INCOME_VAR,
            COUNTABLE_INCOME_OVERRIDE_VAR,
            GROSS_U_OVERRIDE_VAR,
            GROSS_E_OVERRIDE_VAR,
            CSRA_OVERRIDE_VAR,
            MN_EXPENSES_VAR,
            VA_OLD_BILLS_VAR,
            STUDENT_REG_VAR,
            PRIOR_ELIG_VAR,
            AGE_VAR,
            BIRTH_YEAR_VAR,
            ABD_VAR,
            "receives_ssi",
            "medicaid_ltss_is_hospital_inpatient",
            "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
            "medicaid_ltss_setting",
        }
    )

    def _sync_descendant_bitmask_bit(
        src_sim, src_holder, bm_holder, p_tgt, src_bn, bit_flag
    ):
        """Propagate SETTING_EXPLICIT_BIT / HOSP_EXPLICIT_BIT to descendant
        branches (including src_sim itself when writing an ancestor tag
        through a child holder) that already store their own bitmask array
        at ``p_tgt`` without owning ``src_holder`` at ``p_tgt``, while
        never mutating branches that hold an isolated pre-fork snapshot."""
        if src_sim is None or bm_holder is None:
            return
        src_var_nm = getattr(getattr(src_holder, "variable", None), "name", None)
        src_ref_arr = (
            src_holder._get_array_from_storage(p_tgt, src_bn)
            if src_holder is not None
            else None
        )
        desc_q_b = [src_sim]
        seen_b = set()
        while desc_q_b:
            d_sim = desc_q_b.pop(0)
            if id(d_sim) in seen_b:
                continue
            seen_b.add(id(d_sim))
            d_bn = getattr(d_sim, "branch_name", "default")
            d_brs = getattr(d_sim, "branches", None)
            if isinstance(d_brs, dict):
                desc_q_b.extend(d_brs.values())
            if d_bn == src_bn:
                continue
            d_src_h = (
                d_sim.get_holder(src_var_nm)
                if (d_sim is not src_sim and src_var_nm is not None)
                else src_holder
            )
            d_bm_h = (
                d_sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                if d_sim is not src_sim
                else bm_holder
            )
            if d_src_h is None or d_bm_h is None:
                continue
            # Do not leak post-fork parent edits into a child that holds
            # an isolated pre-fork copy of src_holder's ancestor array.
            if d_sim is not src_sim and src_ref_arr is not None:
                d_anc_arr = d_src_h._get_array_from_storage(p_tgt, src_bn)
                if d_anc_arr is not src_ref_arr:
                    continue
            if _branch_owns_stored_array(d_src_h, p_tgt, d_bn):
                continue
            if not _branch_owns_stored_array(d_bm_h, p_tgt, d_bn):
                continue
            d_cur = d_bm_h._get_array_from_storage(p_tgt, d_bn)
            if d_cur is None:
                continue
            d_arr = np.asarray(d_cur, dtype=np.int64)
            if np.all((d_arr & bit_flag) != 0):
                continue
            set_input(
                d_bm_h,
                p_tgt,
                (d_arr | bit_flag).astype(d_bm_h.variable.dtype),
                d_bn,
            )

    @wraps(set_input)
    def set_input_with_ltss_precision(holder, period, array, branch_name="default"):
        var_name = holder.variable.name
        post_build = not _IN_BUILDER_LOAD.get() and not holder.variable.is_neutralized
        sim = getattr(holder, "simulation", None)
        if not post_build or sim is None:
            return set_input(holder, period, array, branch_name)
        if (
            var_name not in _WATCHED_SET_INPUT_VARS
            and not _has_cached_ltss(sim)
            and not np.isscalar(array)
        ):
            return set_input(holder, period, array, branch_name)
        # Skip marker/invalidation side-effects on ignored or exact no-op writes
        # (matches system.py's Simulation.set_input guard so warmed caches stay intact).
        try:
            from policyengine_us.system import (
                _is_ignored_ltss_set_input,
                _is_noop_ltss_sim_set_input,
            )

            if _is_ignored_ltss_set_input(sim, var_name, period):
                return set_input(holder, period, array, branch_name)
            if (
                var_name not in _WATCHED_SET_INPUT_VARS
                and branch_name == getattr(sim, "branch_name", "default")
                and _is_noop_ltss_sim_set_input(sim, var_name, period, array)
            ):
                return set_input(holder, period, array, branch_name)
        except Exception:
            pass
        res_name = PRECISION_RESIDUAL_MAP.get(var_name)
        residual = None
        arr64 = None
        is_noop_write = False
        norm_scalar_arr = None
        if not _IN_INVALIDATION.get():
            try:
                p_norm_np = (
                    period
                    if isinstance(period, pe_periods.Period)
                    else pe_periods.period(period)
                )
                if p_norm_np in _input_periods(holder, branch_name):
                    prev_arr_np = _read_stored(holder, p_norm_np, branch_name)
                    if prev_arr_np is not None:
                        prev_np = np.asarray(prev_arr_np)
                        new_np = np.asarray(array)
                        was_scalar = new_np.ndim == 0 and prev_np.ndim > 0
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
        if res_name is not None:
            try:
                arr64 = _to_float64_array(array)
                arr32_64 = arr64.astype(np.float32).astype(np.float64)
                diff = arr64 - arr32_64
                diff = np.where(np.isfinite(diff), diff, 0.0)
                residual = diff.astype(np.float32)
                if residual.ndim == 0 and norm_scalar_arr is not None:
                    residual = np.full(
                        norm_scalar_arr.shape, float(residual), dtype=np.float32
                    )
            except (TypeError, ValueError, OverflowError, SyntaxError):
                residual = None
        call_array = norm_scalar_arr if norm_scalar_arr is not None else array
        record_inherited_write = False
        if is_noop_write and var_name in _INCOME_COMPANIONS:
            explicit = _explicit_companion_mask(sim, holder, p_norm_np, branch_name)
            is_noop_write = bool(np.all(explicit))
            record_inherited_write = is_noop_write and not holder._stores(
                p_norm_np, branch_name
            )
        # An equal source write is a no-op only while each companion row that
        # is not explicit holds the source value and its precision residual;
        # otherwise, as after the companion is deleted, the write fills it again.
        noop_companion = (
            _synthesized_companion(sim, var_name, p_norm_np) if is_noop_write else None
        )
        if noop_companion is not None and arr64 is not None:
            is_noop_write = _companion_matches_source(
                sim, noop_companion, p_norm_np, branch_name, arr64, residual
            )
        result = set_input(holder, period, call_array, branch_name)
        if record_inherited_write:
            _record_companion_mask(sim, var_name, p_norm_np, branch_name, explicit)
        if is_noop_write and var_name not in (
            "medicaid_ltss_is_hospital_inpatient",
            "medicaid_ltss_setting",
            "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
            ABD_VAR,
            "receives_ssi",
        ):
            mk_nm_np = (
                SPARSE_EXPLICIT_MARKER_MAP.get(var_name)
                or _ALL_MARKER_MAP.get(var_name)
                or {
                    MN_EXPENSES_VAR: MN_EXPENSES_MARKER_VAR,
                    VA_OLD_BILLS_VAR: VA_OLD_BILLS_MARKER_VAR,
                    STUDENT_REG_VAR: STUDENT_REG_MARKER_VAR,
                    PRIOR_ELIG_VAR: PRIOR_ELIG_MARKER_VAR,
                    AGE_VAR: AGE_MARKER_VAR,
                    BIRTH_YEAR_VAR: BIRTH_YEAR_MARKER_VAR,
                    ABD_VAR: ABD_MARKER_VAR,
                }.get(var_name)
            )
            if mk_nm_np is not None and mk_nm_np in sim.tax_benefit_system.variables:
                try:
                    mk_h_np = sim.get_holder(mk_nm_np)
                    if not mk_h_np.variable.is_neutralized:
                        p_mk_np = (
                            p_norm_np.this_year
                            if var_name in _YEAR_MARKER_VARS
                            and hasattr(p_norm_np, "this_year")
                            else p_norm_np
                        )
                        prev_mk_np = _read_stored(mk_h_np, p_mk_np, branch_name)
                        if prev_mk_np is None or not bool(
                            np.all(np.asarray(prev_mk_np, dtype=bool))
                        ):
                            is_noop_write = False
                except Exception:
                    is_noop_write = False
        if is_noop_write and var_name not in (
            "medicaid_ltss_is_hospital_inpatient",
            "medicaid_ltss_setting",
            "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
            ABD_VAR,
            "receives_ssi",
        ):
            if (
                res_name is not None
                and residual is not None
                and res_name in sim.tax_benefit_system.variables
            ):
                rh_np = sim.get_holder(res_name)
                if not rh_np.variable.is_neutralized:
                    try:
                        p_n = (
                            period
                            if isinstance(period, pe_periods.Period)
                            else pe_periods.period(period)
                        )
                        prev_r = _read_stored(rh_np, p_n, branch_name)
                        if prev_r is None and np.all(residual == 0.0):
                            return result
                        if prev_r is not None and np.array_equal(
                            np.asarray(prev_r), np.asarray(residual), equal_nan=True
                        ):
                            return result
                    except Exception:
                        pass
            else:
                return result
        if sim is not None and post_build:
            try:
                period_obj = pe_periods.period(period)
            except Exception:
                period_obj = period
            if var_name == "receives_ssi":
                pb_rec = getattr(sim, "_ltss_post_build_rec_ssi", None)
                if pb_rec is None:
                    pb_rec = set()
                    sim._ltss_post_build_rec_ssi = pb_rec
                pb_rec.add((branch_name, str(period_obj)))
                if getattr(period_obj, "unit", None) == "year":
                    yr_i = period_obj.start.year
                    for m_i in range(1, 13):
                        pb_rec.add((branch_name, f"{yr_i}-{m_i:02d}"))

            if var_name == "is_ssi_aged_blind_disabled":
                pb_s = getattr(holder, "_ltss_post_build_inputs", None)
                if not isinstance(pb_s, set):
                    pb_s = set()
                    holder._ltss_post_build_inputs = pb_s
                pb_s.add((branch_name, period_obj))

            if (
                var_name == "medicaid_ltss_is_hospital_inpatient"
                and getattr(period_obj, "unit", None) == pe_periods.MONTH
                and getattr(period_obj, "size", None) == 1
                and CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables
            ):
                mask_h_hp = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                if mask_h_hp is not None and not mask_h_hp.variable.is_neutralized:
                    n_p_hp = sim.populations["person"].count
                    cur_m_hp = _get_holder_array(mask_h_hp, period_obj, branch_name)
                    base_m_hp = (
                        np.asarray(cur_m_hp, dtype=np.int64)
                        if cur_m_hp is not None
                        else np.zeros(n_p_hp, dtype=np.int64)
                    )
                    set_input(
                        mask_h_hp,
                        period_obj,
                        (base_m_hp | HOSP_EXPLICIT_BIT).astype(
                            mask_h_hp.variable.dtype
                        ),
                        branch_name,
                    )
                    _sync_descendant_bitmask_bit(
                        sim,
                        holder,
                        mask_h_hp,
                        period_obj,
                        branch_name,
                        HOSP_EXPLICIT_BIT,
                    )
            if var_name == "wy_medicaid_ltss_imd_has_pre_age_21_service_days":
                rec_wy = getattr(holder, "_ltss_set_inputs", None)
                holder._ltss_set_inputs = (
                    frozenset(rec_wy) if rec_wy is not None else frozenset()
                ) | {(branch_name, period_obj)}
            if var_name == "medicaid_ltss_setting":
                rec_s = getattr(holder, "_ltss_set_inputs", None)
                holder._ltss_set_inputs = (
                    frozenset(rec_s) if rec_s is not None else frozenset()
                ) | {(branch_name, period_obj)}
                if CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables:
                    mask_h_st = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                    if mask_h_st is not None and not mask_h_st.variable.is_neutralized:
                        n_p_st = sim.populations["person"].count
                        cur_m_st = _get_holder_array(mask_h_st, period_obj, branch_name)
                        base_m_st = (
                            np.asarray(cur_m_st, dtype=np.int64)
                            if cur_m_st is not None
                            else np.zeros(n_p_st, dtype=np.int64)
                        )
                        set_input(
                            mask_h_st,
                            period_obj,
                            (base_m_st | SETTING_EXPLICIT_BIT).astype(
                                mask_h_st.variable.dtype
                            ),
                            branch_name,
                        )
                        _sync_descendant_bitmask_bit(
                            sim,
                            holder,
                            mask_h_st,
                            period_obj,
                            branch_name,
                            SETTING_EXPLICIT_BIT,
                        )

            # Propagate post-build updates from a source month to any Holder-
            # marked synthetically carried months (survives branches & dump/restore).
            var_bit = CARRY_FORWARD_VAR_BITS.get(var_name, 0)
            if (
                var_bit
                and CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables
                and getattr(period_obj, "start", None) is not None
            ):
                mask_h = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                if mask_h is not None:
                    mask_ps = sorted(
                        mask_h.get_input_periods(branch_name=branch_name),
                        key=lambda rp: rp.start,
                    )
                    if period_obj in mask_ps:
                        cur_m_self = _get_holder_array(mask_h, period_obj, branch_name)
                        if cur_m_self is not None:
                            m_self_arr = np.asarray(cur_m_self, dtype=np.int64)
                            if np.any((m_self_arr & var_bit) != 0):
                                set_input(
                                    mask_h,
                                    period_obj,
                                    (m_self_arr & ~var_bit).astype(
                                        mask_h.variable.dtype
                                    ),
                                    branch_name,
                                )
                    later_mask_ps = [
                        mp for mp in mask_ps if mp.start > period_obj.start
                    ]
                    if later_mask_ps:
                        inv_t = _IN_INVALIDATION.set(True)
                        try:
                            all_in_ps = sorted(
                                holder.get_input_periods(branch_name=branch_name),
                                key=lambda rp: rp.start,
                            )
                            res_h_s = (
                                sim.get_holder(res_name)
                                if res_name is not None
                                and res_name in sim.tax_benefit_system.variables
                                else None
                            )
                            for tgt_p in later_mask_ps:
                                m_arr_t = _get_holder_array(mask_h, tgt_p, branch_name)
                                if m_arr_t is None:
                                    continue
                                is_synth_t = (
                                    np.asarray(m_arr_t, dtype=np.int64) & var_bit
                                ) != 0
                                if not np.any(is_synth_t):
                                    continue
                                cur_t = _get_holder_array(holder, tgt_p, branch_name)
                                if cur_t is None:
                                    continue
                                upd_t = np.array(cur_t, copy=True)
                                cur_r = (
                                    _get_holder_array(res_h_s, tgt_p, branch_name)
                                    if res_h_s is not None
                                    else None
                                )
                                upd_r = (
                                    np.array(cur_r, copy=True)
                                    if cur_r is not None
                                    else None
                                )
                                changed_t = False
                                for i_p in np.flatnonzero(is_synth_t):
                                    src_p = None
                                    for rp in reversed(all_in_ps):
                                        if rp.start >= tgt_p.start:
                                            continue
                                        rm_a = _get_holder_array(
                                            mask_h, rp, branch_name
                                        )
                                        if (
                                            rm_a is not None
                                            and i_p < len(rm_a)
                                            and (int(rm_a[i_p]) & var_bit) != 0
                                        ):
                                            continue
                                        src_p = rp
                                        break
                                    if src_p == period_obj:
                                        src_arr = _get_holder_array(
                                            holder, src_p, branch_name
                                        )
                                        if src_arr is not None and i_p < len(src_arr):
                                            upd_t[i_p] = src_arr[i_p]
                                            changed_t = True
                                            if (
                                                upd_r is not None
                                                and res_h_s is not None
                                            ):
                                                upd_r[i_p] = (
                                                    residual[i_p]
                                                    if residual is not None
                                                    and i_p < len(residual)
                                                    else 0.0
                                                )
                                if changed_t:
                                    set_input(holder, tgt_p, upd_t, branch_name)
                                    if upd_r is not None and res_h_s is not None:
                                        set_input(res_h_s, tgt_p, upd_r, branch_name)
                                    _invalidate_ltss_dependents(sim, tgt_p, branch_name)
                        finally:
                            _IN_INVALIDATION.reset(inv_t)

            # Dense post-build set_input overwrites all rows, marking all rows explicit.
            sparse_mk_var = SPARSE_EXPLICIT_MARKER_MAP.get(var_name)
            if (
                sparse_mk_var is not None
                and sparse_mk_var in sim.tax_benefit_system.variables
            ):
                sp_mk_h = sim.get_holder(sparse_mk_var)
                if not sp_mk_h.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    set_input(sp_mk_h, period, np.ones(n_p, dtype=bool), branch_name)

            if residual is not None and res_name in sim.tax_benefit_system.variables:
                res_holder = sim.get_holder(res_name)
                if not res_holder.variable.is_neutralized:
                    set_input(res_holder, period, residual, branch_name)
            if (
                var_name == MN_EXPENSES_VAR
                and MN_EXPENSES_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                mk_holder = sim.get_holder(MN_EXPENSES_MARKER_VAR)
                if not mk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    set_input(mk_holder, period, np.ones(n_p, dtype=bool), branch_name)
            if (
                var_name == VA_OLD_BILLS_VAR
                and VA_OLD_BILLS_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                ob_holder = sim.get_holder(VA_OLD_BILLS_MARKER_VAR)
                if not ob_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    set_input(ob_holder, period, np.ones(n_p, dtype=bool), branch_name)
            if (
                var_name == STUDENT_REG_VAR
                and STUDENT_REG_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                smk_holder = sim.get_holder(STUDENT_REG_MARKER_VAR)
                if not smk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    set_input(smk_holder, period, np.ones(n_p, dtype=bool), branch_name)
            if (
                var_name == PRIOR_ELIG_VAR
                and PRIOR_ELIG_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                pmk_holder = sim.get_holder(PRIOR_ELIG_MARKER_VAR)
                if not pmk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    if getattr(period_obj, "unit", None) == pe_periods.YEAR:
                        yr_pe = period_obj.start.year
                        for m_pe in range(1, 13):
                            set_input(
                                pmk_holder,
                                f"{yr_pe}-{m_pe:02d}",
                                np.ones(n_p, dtype=bool),
                                branch_name,
                            )
                    else:
                        set_input(
                            pmk_holder, period, np.ones(n_p, dtype=bool), branch_name
                        )
            if (
                var_name == AGE_VAR
                and AGE_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                amk_holder = sim.get_holder(AGE_MARKER_VAR)
                if not amk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    yr_age = (
                        period_obj.this_year
                        if hasattr(period_obj, "this_year")
                        else period
                    )
                    set_input(amk_holder, yr_age, np.ones(n_p, dtype=bool), branch_name)
            if (
                var_name == BIRTH_YEAR_VAR
                and BIRTH_YEAR_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                bmk_holder = sim.get_holder(BIRTH_YEAR_MARKER_VAR)
                if not bmk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    yr_by = (
                        period_obj.this_year
                        if hasattr(period_obj, "this_year")
                        else period
                    )
                    set_input(bmk_holder, yr_by, np.ones(n_p, dtype=bool), branch_name)

            if var_name in _INCOME_COMPANIONS:
                _record_companion_mask(
                    sim,
                    var_name,
                    period_obj,
                    branch_name,
                    np.ones(sim.populations["person"].count, dtype=bool),
                )
            if (
                var_name == ABD_VAR
                and ABD_MARKER_VAR in sim.tax_benefit_system.variables
            ):
                abmk_holder = sim.get_holder(ABD_MARKER_VAR)
                if not abmk_holder.variable.is_neutralized:
                    n_p = sim.populations["person"].count
                    yr_abd = (
                        period_obj.this_year
                        if hasattr(period_obj, "this_year")
                        else period
                    )
                    set_input(
                        abmk_holder, yr_abd, np.ones(n_p, dtype=bool), branch_name
                    )
            companion = _synthesized_companion(sim, var_name, period_obj)
            if companion is not None and arr64 is not None:
                override = sim.get_holder(companion)
                explicit = _explicit_companion_mask(
                    sim, override, period_obj, branch_name
                )
                if not override.variable.is_neutralized and not np.all(explicit):
                    overrides = arr64.astype(np.float32)
                    if np.any(explicit):
                        current = _read_stored(override, period_obj, branch_name)
                        if current is None:
                            current = override.variable.default_value
                        overrides = np.where(explicit, current, overrides)
                    set_input(override, period, overrides, branch_name)
                    _record_companion_mask(
                        sim, companion, period_obj, branch_name, explicit
                    )
                    precision_holder = (
                        _synthesized_precision(sim, companion, period_obj)
                        if residual is not None
                        else None
                    )
                    if precision_holder is not None:
                        precision_values = residual
                        if np.any(explicit):
                            current_precision = _read_stored(
                                precision_holder, period_obj, branch_name
                            )
                            precision_values = np.where(
                                explicit,
                                current_precision
                                if current_precision is not None
                                else 0,
                                residual,
                            )
                        set_input(
                            precision_holder, period, precision_values, branch_name
                        )
                    elif residual is not None:
                        _clear_ignored_precision(
                            sim, companion, period_obj, branch_name, explicit
                        )
            if (
                var_name in _ALL_MARKER_MAP
                and var_name not in (AGE_VAR, STUDENT_REG_VAR)
                and _ALL_MARKER_MAP[var_name] in sim.tax_benefit_system.variables
            ):
                b9_mk_h = sim.get_holder(_ALL_MARKER_MAP[var_name])
                if not b9_mk_h.variable.is_neutralized:
                    n_p_b9 = sim.populations["person"].count
                    p_mk_b9 = (
                        period_obj.this_year
                        if var_name in _YEAR_MARKER_VARS
                        and hasattr(period_obj, "this_year")
                        else period
                    )
                    set_input(
                        b9_mk_h, p_mk_b9, np.ones(n_p_b9, dtype=bool), branch_name
                    )
            if _should_invalidate_ltss(var_name, sim):
                inv_p = (
                    None
                    if getattr(holder.variable, "definition_period", None)
                    == pe_periods.ETERNITY
                    else period_obj
                )
                _invalidate_ltss_dependents(
                    sim, inv_p, branch_name=branch_name, trigger_var=var_name
                )
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision

    orig_delete_arrays = Holder.delete_arrays
    if not getattr(orig_delete_arrays, "_cleans_ltss_mn_companion", False):

        def _period_matches_delete(cand_p, del_p):
            if del_p is None:
                return True
            try:
                return cand_p == del_p or (
                    del_p.start <= cand_p.start and cand_p.stop <= del_p.stop
                )
            except Exception:
                return cand_p == del_p

        def _clear_companion_masks(sim, variable_name, period, branch):
            masks = getattr(sim, "_ltss_explicit_companion_override_masks", None)
            if not masks:
                return
            for key in tuple(masks):
                name, month, stored_branch = key
                if (
                    name == variable_name
                    and stored_branch == branch
                    and _period_matches_delete(month, period)
                ):
                    del masks[key]

        def _inherited_array(holder, month, branch):
            """The array ``holder`` reads for ``month`` without ``branch``'s
            own: the first of ``branch``'s ancestors (``_lookup_order``)
            that stores one."""
            for name in _lookup_order(holder, branch)[1:]:
                if holder._stores(month, name):
                    return holder._get_array_from_storage(month, name)
            return None

        def _delete_synthesized_companion(
            sim, variable_name, period, branch, source=None
        ):
            """Revert the companion rows ``branch`` synthesized for the months
            in ``period``, skipping months where ``source`` stores an input on
            ``branch`` itself (a calculated value there does not count).
            Returns whether any month was reverted."""
            override = sim.get_holder(variable_name)
            precision_name = PRECISION_RESIDUAL_MAP[variable_name]
            precision = (
                sim.get_holder(precision_name)
                if precision_name in sim.tax_benefit_system.variables
                else None
            )
            holders = [stored for stored in (override, precision) if stored is not None]
            reverted = False
            for month in _input_periods(override, branch):
                if (
                    not _period_matches_delete(month, period)
                    or not override._stores(month, branch)
                    or (source is not None and source._is_input(month, branch))
                ):
                    continue
                explicit = _explicit_companion_mask(sim, override, month, branch)
                if np.all(explicit):
                    continue
                reverted = True
                # Rows synthesized on this branch revert to what the branch
                # inherits, else to the unset default.
                stored_rows = {}
                for stored in holders:
                    inherited = _inherited_array(stored, month, branch)
                    stored_rows[stored.variable.name] = (
                        stored._get_array_from_storage(month, branch),
                        stored.variable.default_value
                        if inherited is None
                        else inherited,
                    )
                # A branch whose explicit rows repeat the rows it inherits
                # deletes its own arrays and reads the inherited ones.
                preserve_explicit = bool(np.any(explicit)) and not (
                    _inherited_array(override, month, branch) is not None
                    and all(
                        values is None or bool(np.all(~explicit | (values == fallback)))
                        for values, fallback in stored_rows.values()
                    )
                )
                for stored in holders:
                    values, fallback = stored_rows[stored.variable.name]
                    if preserve_explicit:
                        if values is None:
                            continue
                        updated = np.where(explicit, values, fallback)
                        set_input(stored, month, updated, branch)
                    else:
                        orig_delete_arrays(stored, month, branch_name=branch)
                    _evict_fast_cache(sim, stored.variable.name, month)
                if preserve_explicit:
                    _record_companion_mask(sim, variable_name, month, branch, explicit)
                else:
                    _clear_companion_masks(sim, variable_name, month, branch)
            return reverted

        def _branch_owns_stored_array(holder_obj, p_check, bn_check):
            try:
                return holder_obj._get_array_from_storage(p_check, bn_check) is not None
            except Exception:
                return False

        @wraps(orig_delete_arrays)
        def delete_arrays_with_ltss_cleanup(holder, period=None, *args, **kwargs):
            var_name = holder.variable.name
            res = orig_delete_arrays(holder, period, *args, **kwargs)
            sim = getattr(holder, "simulation", None)
            if sim is None or (
                var_name not in _WATCHED_SET_INPUT_VARS and not _has_cached_ltss(sim)
            ):
                return res
            if not _IN_BUILDER_LOAD.get() and not _IN_INVALIDATION.get():
                p_obj = None
                if period is not None:
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                target_bn = args[0] if args else kwargs.get("branch_name", "default")
                companions = []
                res_name = PRECISION_RESIDUAL_MAP.get(var_name)
                if res_name is not None:
                    companions.append(res_name)
                if var_name == MN_EXPENSES_VAR:
                    companions.append(MN_EXPENSES_MARKER_VAR)
                elif var_name == VA_OLD_BILLS_VAR:
                    companions.append(VA_OLD_BILLS_MARKER_VAR)
                elif var_name == STUDENT_REG_VAR:
                    companions.append(STUDENT_REG_MARKER_VAR)
                elif var_name == PRIOR_ELIG_VAR:
                    companions.append(PRIOR_ELIG_MARKER_VAR)
                elif var_name == AGE_VAR:
                    companions.append(AGE_MARKER_VAR)
                elif var_name == BIRTH_YEAR_VAR:
                    companions.append(BIRTH_YEAR_MARKER_VAR)
                elif var_name == ABD_VAR:
                    companions.append(ABD_MARKER_VAR)
                sparse_comp = SPARSE_EXPLICIT_MARKER_MAP.get(var_name)
                if sparse_comp is not None:
                    companions.append(sparse_comp)
                if (
                    var_name in _ALL_MARKER_MAP
                    and _ALL_MARKER_MAP[var_name] not in companions
                ):
                    companions.append(_ALL_MARKER_MAP[var_name])
                inv_tok = _IN_INVALIDATION.set(True)
                try:
                    sim_bn = getattr(sim, "branch_name", "default")
                    eff_bn = target_bn if target_bn is not None else sim_bn
                    if var_name in _INCOME_COMPANIONS:
                        _clear_companion_masks(sim, var_name, p_obj, eff_bn)
                    income_companion = _INCOME_COMPANION_BY_SOURCE.get(var_name)
                    if income_companion in sim.tax_benefit_system.variables:
                        _delete_synthesized_companion(
                            sim, income_companion, p_obj, eff_bn
                        )
                        # Simulation.delete_arrays deletes this simulation's
                        # own branch before its ancestors. Each branch that
                        # reads through eff_bn reverts its synthesized rows
                        # again, nearest first, against the rows it now
                        # inherits, for months where it stores no source
                        # input.
                        readable = holder._readable_branches(sim_bn)
                        if eff_bn in readable:
                            for below in reversed(readable[: readable.index(eff_bn)]):
                                if _delete_synthesized_companion(
                                    sim, income_companion, p_obj, below, holder
                                ) and _should_invalidate_ltss(var_name, sim):
                                    _invalidate_ltss_dependents(
                                        sim,
                                        p_obj,
                                        branch_name=below,
                                        trigger_var=var_name,
                                    )
                    # Delete companions on the exact target branch FIRST so
                    # any precision residuals rebuilt by carry-forward below
                    # are never discarded immediately after being restored.
                    for comp in companions:
                        if comp in sim.tax_benefit_system.variables:
                            comp_h = sim.get_holder(comp)
                            if comp_h is not None:
                                orig_delete_arrays(
                                    comp_h, period, branch_name=target_bn
                                )
                                _evict_fast_cache(sim, comp, p_obj)
                    # Reconcile HOSP_EXPLICIT_BIT in CARRY_SYNTH_BITMASK_VAR when
                    # deleting a branch or default override on
                    # medicaid_ltss_is_hospital_inpatient so inherited multi-month
                    # hospital spans are never masked by stale child provenance.
                    if (
                        var_name == "medicaid_ltss_is_hospital_inpatient"
                        and CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables
                    ):
                        mask_h_hosp = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                        if mask_h_hosp is not None:
                            all_hm_ps = list(
                                mask_h_hosp.get_input_periods(branch_name=eff_bn)
                            )
                            if p_obj is None:
                                check_hm_ps = all_hm_ps
                            else:
                                check_hm_ps = [
                                    mp
                                    for mp in all_hm_ps
                                    if p_obj.start <= mp.start and mp.stop <= p_obj.stop
                                ]
                                if (
                                    getattr(p_obj, "unit", None) == "month"
                                    and p_obj not in check_hm_ps
                                ):
                                    check_hm_ps.append(p_obj)
                            eff_sim_h = sim if eff_bn == sim_bn else None
                            cur_rh = sim
                            seen_up_h = set()
                            while cur_rh is not None and id(cur_rh) not in seen_up_h:
                                seen_up_h.add(id(cur_rh))
                                if (
                                    eff_sim_h is None
                                    and getattr(cur_rh, "branch_name", "default")
                                    == eff_bn
                                ):
                                    eff_sim_h = cur_rh
                                p_rh = getattr(
                                    cur_rh, "parent_branch", None
                                ) or getattr(cur_rh, "parent", None)
                                if p_rh is None:
                                    break
                                cur_rh = p_rh
                            if eff_sim_h is None:
                                st_h = [cur_rh]
                                seen_h = set()
                                while st_h:
                                    nd_h = st_h.pop()
                                    if id(nd_h) in seen_h:
                                        continue
                                    seen_h.add(id(nd_h))
                                    if (
                                        getattr(nd_h, "branch_name", "default")
                                        == eff_bn
                                    ):
                                        eff_sim_h = nd_h
                                        break
                                    brs_h = getattr(nd_h, "branches", None)
                                    if isinstance(brs_h, dict):
                                        st_h.extend(brs_h.values())

                            def _reconcile_hosp_branch(br_sim_r, br_nm_r):
                                # Never mutate or evict caches on a read-only
                                # descendant branch during parent-deletion
                                # propagation (still reconcile the caller's own
                                # explicitly targeted eff_bn, and continue BFS
                                # to mutable grandchildren below).
                                if br_nm_r != eff_bn and getattr(
                                    br_sim_r, "read_only", False
                                ):
                                    return
                                if br_nm_r == "default":
                                    par_sim_r = None
                                else:
                                    par_sim_r = (
                                        getattr(br_sim_r, "parent_branch", None)
                                        or getattr(br_sim_r, "parent", None)
                                        if br_sim_r is not None
                                        else None
                                    )
                                for cp_h in check_hm_ps:
                                    if (
                                        cp_h is None
                                        or not _branch_owns_stored_array(
                                            mask_h_hosp, cp_h, br_nm_r
                                        )
                                        or _branch_owns_stored_array(
                                            holder, cp_h, br_nm_r
                                        )
                                    ):
                                        continue
                                    ch_hm = _get_holder_array(
                                        mask_h_hosp, cp_h, br_nm_r
                                    )
                                    if ch_hm is None:
                                        continue
                                    ch_hi = np.asarray(ch_hm, dtype=np.int64)
                                    par_hm = None
                                    if br_nm_r != "default":
                                        anc_h = par_sim_r
                                        seen_ah = set()
                                        while (
                                            anc_h is not None
                                            and id(anc_h) not in seen_ah
                                        ):
                                            seen_ah.add(id(anc_h))
                                            anc_bn_h = getattr(
                                                anc_h, "branch_name", "default"
                                            )
                                            if _branch_owns_stored_array(
                                                mask_h_hosp, cp_h, anc_bn_h
                                            ):
                                                par_hm = _get_holder_array(
                                                    mask_h_hosp, cp_h, anc_bn_h
                                                )
                                                break
                                            anc_h = getattr(
                                                anc_h, "parent_branch", None
                                            ) or getattr(anc_h, "parent", None)
                                        if par_hm is None and _branch_owns_stored_array(
                                            mask_h_hosp, cp_h, "default"
                                        ):
                                            par_hm = _get_holder_array(
                                                mask_h_hosp, cp_h, "default"
                                            )
                                    par_hbits = (
                                        np.asarray(par_hm, dtype=np.int64)
                                        & HOSP_EXPLICIT_BIT
                                        if par_hm is not None
                                        else 0
                                    )
                                    br_set_h_chk = (
                                        br_sim_r.get_holder("medicaid_ltss_setting")
                                        if br_sim_r is not None
                                        else None
                                    )
                                    br_owns_set_h = bool(
                                        br_set_h_chk is not None
                                        and _branch_owns_stored_array(
                                            br_set_h_chk, cp_h, br_nm_r
                                        )
                                    )
                                    rest_hm = (ch_hi & ~HOSP_EXPLICIT_BIT) | par_hbits
                                    is_redundant_child = (
                                        br_nm_r != "default"
                                        and not br_owns_set_h
                                        and (
                                            (
                                                par_hm is not None
                                                and np.array_equal(
                                                    rest_hm,
                                                    np.asarray(par_hm, dtype=np.int64),
                                                )
                                            )
                                            or (par_hm is None and np.all(rest_hm == 0))
                                        )
                                    )
                                    if is_redundant_child:
                                        orig_delete_arrays(
                                            mask_h_hosp, cp_h, branch_name=br_nm_r
                                        )
                                        if br_sim_r is not None and not getattr(
                                            br_sim_r, "read_only", False
                                        ):
                                            _evict_fast_cache(
                                                br_sim_r, CARRY_SYNTH_BITMASK_VAR, cp_h
                                            )
                                    elif not np.array_equal(ch_hi, rest_hm):
                                        set_input(
                                            mask_h_hosp,
                                            cp_h,
                                            rest_hm.astype(mask_h_hosp.variable.dtype),
                                            br_nm_r,
                                        )
                                        if br_sim_r is not None and not getattr(
                                            br_sim_r, "read_only", False
                                        ):
                                            _evict_fast_cache(
                                                br_sim_r, CARRY_SYNTH_BITMASK_VAR, cp_h
                                            )

                            _reconcile_hosp_branch(eff_sim_h, eff_bn)
                            # Propagate reconciliation to descendant branches that do
                            # not own a local hospital override at cp_h so nested
                            # parent deletions never leave stale child HOSP_EXPLICIT_BIT.
                            if eff_sim_h is not None:
                                desc_q = list(
                                    (
                                        getattr(eff_sim_h, "branches", None) or {}
                                    ).values()
                                )
                                # Core omits branches forked from a read-only
                                # simulation from eff_sim_h.branches; walk the
                                # calling holder's simulation chain back to
                                # eff_sim_h so unregistered grandchildren also
                                # reconcile their HOSP_EXPLICIT_BIT cleanly.
                                chain_to_eff = []
                                cur_c = sim
                                seen_c = set()
                                while cur_c is not None and id(cur_c) not in seen_c:
                                    seen_c.add(id(cur_c))
                                    if cur_c is eff_sim_h:
                                        desc_q.extend(reversed(chain_to_eff))
                                        break
                                    chain_to_eff.append(cur_c)
                                    cur_c = getattr(
                                        cur_c, "parent_branch", None
                                    ) or getattr(cur_c, "parent_simulation", None)
                                seen_desc = {id(eff_sim_h)}
                                while desc_q:
                                    d_sim = desc_q.pop(0)
                                    if id(d_sim) in seen_desc:
                                        continue
                                    seen_desc.add(id(d_sim))
                                    d_bn = getattr(d_sim, "branch_name", "default")
                                    _reconcile_hosp_branch(d_sim, d_bn)
                                    d_brs = getattr(d_sim, "branches", None)
                                    if isinstance(d_brs, dict):
                                        desc_q.extend(d_brs.values())
                    # Reconcile synthesized per-person carry-forward rows from
                    # the Holder-backed bitmask on eff_bn only (never touching
                    # a child branch when deleting from branch_name="default").
                    var_bit_del = CARRY_FORWARD_VAR_BITS.get(var_name, 0)
                    if (
                        var_bit_del
                        and CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables
                    ):
                        mask_h_d = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                        if mask_h_d is not None:
                            # If a child branch previously overrode a synthesized
                            # month (clearing var_bit_del on its branch) and now
                            # deletes that exact branch override, restore the
                            # inherited parent synth bit ONLY for periods wholly
                            # contained in p_obj whose branch-local array was
                            # actually removed (never on sub-month deletes like
                            # day:2026-08-15).
                            if eff_bn != "default":
                                # Resolve the true parent branch of `eff_bn`
                                # (even when a grandchild deletes on its parent
                                # branch so `eff_bn != sim_bn`).
                                def _find_branch_sim(root_sim, target_name):
                                    cur_r = root_sim
                                    while True:
                                        p_r = getattr(
                                            cur_r, "parent_branch", None
                                        ) or getattr(cur_r, "parent", None)
                                        if p_r is None:
                                            break
                                        cur_r = p_r
                                    stack = [cur_r]
                                    seen_ids = set()
                                    while stack:
                                        node = stack.pop()
                                        if id(node) in seen_ids:
                                            continue
                                        seen_ids.add(id(node))
                                        if (
                                            getattr(node, "branch_name", "default")
                                            == target_name
                                        ):
                                            return node
                                        brs = getattr(node, "branches", None)
                                        if isinstance(brs, dict):
                                            stack.extend(brs.values())
                                    return None

                                eff_sim = (
                                    sim
                                    if eff_bn == sim_bn
                                    else _find_branch_sim(sim, eff_bn)
                                )
                                parent_sim = (
                                    getattr(eff_sim, "parent_branch", None)
                                    or getattr(eff_sim, "parent", None)
                                    if eff_sim is not None
                                    else None
                                )
                                parent_bn = (
                                    getattr(parent_sim, "branch_name", "default")
                                    if parent_sim is not None
                                    else "default"
                                )
                                all_mask_ps = list(
                                    mask_h_d.get_input_periods(branch_name=eff_bn)
                                )
                                if p_obj is None:
                                    check_ps = all_mask_ps
                                else:
                                    check_ps = [
                                        mp
                                        for mp in all_mask_ps
                                        if p_obj.start <= mp.start
                                        and mp.stop <= p_obj.stop
                                    ]
                                    if (
                                        getattr(p_obj, "unit", None) == "month"
                                        and p_obj not in check_ps
                                    ):
                                        check_ps.append(p_obj)
                                for cp in check_ps:
                                    if (
                                        cp is None
                                        or not _branch_owns_stored_array(
                                            mask_h_d, cp, eff_bn
                                        )
                                        or _branch_owns_stored_array(holder, cp, eff_bn)
                                    ):
                                        continue
                                    ch_m = _get_holder_array(mask_h_d, cp, eff_bn)
                                    # Walk the true ancestor chain starting at
                                    # parent_sim (never falling back through a
                                    # descendant caller's branch) to find the
                                    # nearest owning ancestor's mask at `cp`.
                                    par_m = None
                                    anc_sim = parent_sim
                                    seen_anc = set()
                                    while (
                                        anc_sim is not None
                                        and id(anc_sim) not in seen_anc
                                    ):
                                        seen_anc.add(id(anc_sim))
                                        anc_bn = getattr(
                                            anc_sim, "branch_name", "default"
                                        )
                                        if _branch_owns_stored_array(
                                            mask_h_d, cp, anc_bn
                                        ):
                                            par_m = _get_holder_array(
                                                mask_h_d, cp, anc_bn
                                            )
                                            break
                                        anc_sim = getattr(
                                            anc_sim, "parent_branch", None
                                        ) or getattr(anc_sim, "parent", None)
                                    if par_m is None and _branch_owns_stored_array(
                                        mask_h_d, cp, "default"
                                    ):
                                        par_m = _get_holder_array(
                                            mask_h_d, cp, "default"
                                        )
                                    if ch_m is not None:
                                        ch_i = np.asarray(ch_m, dtype=np.int64)
                                        par_bits = (
                                            np.asarray(par_m, dtype=np.int64)
                                            & var_bit_del
                                            if par_m is not None
                                            else 0
                                        )
                                        restored_m = (ch_i & ~var_bit_del) | par_bits
                                        if not np.array_equal(ch_i, restored_m):
                                            set_input(
                                                mask_h_d,
                                                cp,
                                                restored_m.astype(
                                                    mask_h_d.variable.dtype
                                                ),
                                                eff_bn,
                                            )
                            mask_ps_d = sorted(
                                mask_h_d.get_input_periods(branch_name=eff_bn),
                                key=lambda rp: rp.start,
                            )
                            rem_in_ps = sorted(
                                holder.get_input_periods(branch_name=eff_bn),
                                key=lambda rp: rp.start,
                            )
                            def_val = holder.variable.default_value
                            res_h = (
                                sim.get_holder(res_name)
                                if res_name is not None
                                and res_name in sim.tax_benefit_system.variables
                                else None
                            )
                            for e_target in mask_ps_d:
                                if (
                                    p_obj is not None
                                    and getattr(p_obj, "start", None) is not None
                                    and e_target.start < p_obj.start
                                ):
                                    continue
                                m_arr_d = _get_holder_array(mask_h_d, e_target, eff_bn)
                                if m_arr_d is None:
                                    continue
                                m_int_d = np.asarray(m_arr_d, dtype=np.int64)
                                is_synth_d = (m_int_d & var_bit_del) != 0
                                if not np.any(is_synth_d):
                                    continue
                                cur_t = _get_holder_array(holder, e_target, eff_bn)
                                if cur_t is None:
                                    # When `e_target` was completely deleted from
                                    # `holder` (no stored or inherited array
                                    # remains), NEVER manufacture a dense array
                                    # that would block normal carry-forward;
                                    # simply clear `var_bit_del` in the mask.
                                    cleared_m = m_int_d & ~var_bit_del
                                    if np.any(cleared_m != 0):
                                        set_input(
                                            mask_h_d,
                                            e_target,
                                            cleared_m.astype(mask_h_d.variable.dtype),
                                            eff_bn,
                                        )
                                    else:
                                        orig_delete_arrays(
                                            mask_h_d, e_target, branch_name=eff_bn
                                        )
                                    if _should_invalidate_ltss(var_name, sim):
                                        _invalidate_ltss_dependents(
                                            sim, e_target, branch_name=eff_bn
                                        )
                                    continue
                                upd_t = np.array(cur_t, copy=True)
                                cur_r = (
                                    _get_holder_array(res_h, e_target, eff_bn)
                                    if res_h is not None
                                    else None
                                )
                                upd_r = (
                                    np.array(cur_r, copy=True)
                                    if cur_r is not None
                                    else (
                                        np.zeros(len(upd_t), dtype=res_h.variable.dtype)
                                        if res_h is not None
                                        else None
                                    )
                                )
                                new_m_int = m_int_d.copy()
                                mask_changed = False
                                for i_p in np.flatnonzero(is_synth_d):
                                    src_p = None
                                    for rp in reversed(rem_in_ps):
                                        if rp.start >= e_target.start:
                                            continue
                                        rm_a = _get_holder_array(mask_h_d, rp, eff_bn)
                                        if (
                                            rm_a is not None
                                            and i_p < len(rm_a)
                                            and (int(rm_a[i_p]) & var_bit_del) != 0
                                        ):
                                            continue
                                        src_p = rp
                                        break
                                    if src_p is not None:
                                        src_arr = _get_holder_array(
                                            holder, src_p, eff_bn
                                        )
                                        if src_arr is not None and i_p < len(src_arr):
                                            upd_t[i_p] = src_arr[i_p]
                                            if upd_r is not None and res_h is not None:
                                                sr_arr = _get_holder_array(
                                                    res_h, src_p, eff_bn
                                                )
                                                upd_r[i_p] = (
                                                    sr_arr[i_p]
                                                    if sr_arr is not None
                                                    and i_p < len(sr_arr)
                                                    else 0.0
                                                )
                                            continue
                                    upd_t[i_p] = (
                                        def_val.index
                                        if hasattr(def_val, "index")
                                        else def_val
                                    )
                                    if upd_r is not None:
                                        upd_r[i_p] = 0.0
                                    new_m_int[i_p] = new_m_int[i_p] & ~var_bit_del
                                    mask_changed = True
                                if hasattr(cur_t, "possible_values"):
                                    from policyengine_core.enums import EnumArray

                                    set_input(
                                        holder,
                                        e_target,
                                        EnumArray(upd_t, cur_t.possible_values),
                                        eff_bn,
                                    )
                                else:
                                    set_input(holder, e_target, upd_t, eff_bn)
                                if (
                                    upd_r is not None
                                    and res_h is not None
                                    and (cur_r is not None or np.any(upd_r != 0))
                                ):
                                    set_input(res_h, e_target, upd_r, eff_bn)
                                if mask_changed:
                                    set_input(
                                        mask_h_d,
                                        e_target,
                                        new_m_int.astype(mask_h_d.variable.dtype),
                                        eff_bn,
                                    )
                                if _should_invalidate_ltss(var_name, sim):
                                    _invalidate_ltss_dependents(
                                        sim, e_target, branch_name=eff_bn
                                    )
                    if var_name == "is_ssi_aged_blind_disabled":
                        pb_del = getattr(holder, "_ltss_post_build_inputs", None)
                        if isinstance(pb_del, set):
                            for k_pb in list(pb_del):
                                if k_pb[0] == eff_bn and _period_matches_delete(
                                    k_pb[1], p_obj
                                ):
                                    pb_del.discard(k_pb)
                    if var_name == "wy_medicaid_ltss_imd_has_pre_age_21_service_days":
                        rec_wy_del = getattr(holder, "_ltss_set_inputs", None)
                        if isinstance(rec_wy_del, set):
                            for k_rec in list(rec_wy_del):
                                if k_rec[0] == eff_bn and _period_matches_delete(
                                    k_rec[1], p_obj
                                ):
                                    rec_wy_del.discard(k_rec)
                    if var_name == "medicaid_ltss_setting":
                        rec_del = getattr(holder, "_ltss_set_inputs", None)
                        if isinstance(rec_del, set):
                            for k_rec in list(rec_del):
                                if k_rec[0] == eff_bn and _period_matches_delete(
                                    k_rec[1], p_obj
                                ):
                                    rec_del.discard(k_rec)
                        if CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables:
                            bm_del_h = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
                            if bm_del_h is not None:

                                def _delete_exact_bm_period(h_bm, exact_p, bn_bm):
                                    """Delete ONLY exact_p from h_bm on bn_bm without
                                    wiping narrower stored periods (such as an exact
                                    month holding HOSP_EXPLICIT_BIT inside a deleted
                                    multi-month setting span)."""
                                    preserved = []
                                    for op in list(
                                        h_bm.get_input_periods(branch_name=bn_bm)
                                    ):
                                        if op == exact_p:
                                            continue
                                        if _period_matches_delete(
                                            op, exact_p
                                        ) and _branch_owns_stored_array(
                                            h_bm, op, bn_bm
                                        ):
                                            o_arr = h_bm._get_array_from_storage(
                                                op, bn_bm
                                            )
                                            if o_arr is not None:
                                                preserved.append(
                                                    (op, np.array(o_arr, copy=True))
                                                )
                                    orig_delete_arrays(h_bm, exact_p, branch_name=bn_bm)
                                    for op, o_arr in preserved:
                                        set_input(h_bm, op, o_arr, bn_bm)

                                def _reconcile_setting_bit_branch(
                                    br_sim_s, br_bn_s, bm_p_s
                                ):
                                    br_own_set_h = (
                                        br_sim_s.get_holder("medicaid_ltss_setting")
                                        if br_sim_s is not None
                                        else holder
                                    )
                                    br_own_bm_h = (
                                        br_sim_s.get_holder(CARRY_SYNTH_BITMASK_VAR)
                                        if br_sim_s is not None
                                        else bm_del_h
                                    )
                                    if getattr(
                                        getattr(br_own_bm_h, "simulation", None),
                                        "read_only",
                                        False,
                                    ):
                                        return
                                    if br_own_set_h is None:
                                        br_own_set_h = holder
                                    if br_own_bm_h is None:
                                        br_own_bm_h = bm_del_h
                                    owns_bm = _branch_owns_stored_array(
                                        br_own_bm_h, bm_p_s, br_bn_s
                                    )
                                    owns_set = _branch_owns_stored_array(
                                        br_own_set_h, bm_p_s, br_bn_s
                                    )
                                    if not owns_bm:
                                        # Batch 8 R45 P2 #9: if a descendant branch
                                        # owns its own setting array at bm_p_s but
                                        # previously relied on an inherited bitmap
                                        # from eff_bn, materialize SETTING_EXPLICIT_BIT
                                        # on (bm_p_s, br_bn_s) before eff_bn is cleared.
                                        if owns_set and br_bn_s != eff_bn:
                                            inh_bm = br_own_bm_h.get_array(
                                                bm_p_s, branch_name=br_bn_s
                                            )
                                            if inh_bm is not None:
                                                mat_bm = (
                                                    np.asarray(inh_bm, dtype=np.int64)
                                                    | SETTING_EXPLICIT_BIT
                                                )
                                            else:
                                                own_st_arr = br_own_set_h._get_array_from_storage(
                                                    bm_p_s, br_bn_s
                                                )
                                                n_st = (
                                                    len(own_st_arr)
                                                    if own_st_arr is not None
                                                    else 0
                                                )
                                                if n_st == 0:
                                                    return
                                                mat_bm = np.full(
                                                    n_st,
                                                    SETTING_EXPLICIT_BIT,
                                                    dtype=np.int64,
                                                )
                                            set_input(
                                                br_own_bm_h,
                                                bm_p_s,
                                                mat_bm.astype(
                                                    br_own_bm_h.variable.dtype
                                                ),
                                                br_bn_s,
                                            )
                                        return
                                    bm_cur_s = br_own_bm_h._get_array_from_storage(
                                        bm_p_s, br_bn_s
                                    )
                                    if bm_cur_s is None:
                                        return
                                    # Preserve the exact per-row SETTING_EXPLICIT_BIT
                                    # from the nearest remaining ancestor (or self)
                                    # that still owns medicaid_ltss_setting at bm_p_s,
                                    # so deleting a child's setting override while
                                    # keeping a child hospital flag never drops the
                                    # parent's SETTING_EXPLICIT_BIT on dump/restore.
                                    cur_as = br_sim_s
                                    seen_as = set()
                                    anc_as = []
                                    while (
                                        cur_as is not None and id(cur_as) not in seen_as
                                    ):
                                        seen_as.add(id(cur_as))
                                        anc_as.append(
                                            (
                                                cur_as,
                                                getattr(
                                                    cur_as, "branch_name", "default"
                                                ),
                                            )
                                        )
                                        cur_as = getattr(
                                            cur_as, "parent_branch", None
                                        ) or getattr(cur_as, "parent_simulation", None)
                                    if not anc_as:
                                        anc_as = [(br_sim_s, br_bn_s)]
                                    if all(bn_x != "default" for _, bn_x in anc_as):
                                        anc_as.append((br_sim_s, "default"))
                                    # When reconciling an ancestor tag `eff_bn != sim_bn`
                                    # on `sim`'s private holder, start the ancestor walk
                                    # at `br_bn_s` so descendant tags (like `sim_bn`) are
                                    # never mistaken for ancestors of `br_bn_s`.
                                    for _idx_a, (_, _bn_a) in enumerate(anc_as):
                                        if _bn_a == br_bn_s:
                                            anc_as = anc_as[_idx_a:]
                                            break
                                    anc_set_bits = np.zeros(
                                        np.asarray(bm_cur_s).shape, dtype=np.int64
                                    )
                                    # Pass 1 (Batch 8 R43 P2 #9): exhaust br_sim_s's own
                                    # snapshotted holders across ALL ancestor tags ab_s
                                    # before consulting any live parent/middle branch, so
                                    # nested branches always honor their own pre-fork
                                    # snapshot rather than post-fork live edits.
                                    _found_own_snap = False
                                    for _a_sim_s, ab_s in anc_as:
                                        if _branch_owns_stored_array(
                                            br_own_set_h, bm_p_s, ab_s
                                        ):
                                            ab_bm = br_own_bm_h._get_array_from_storage(
                                                bm_p_s, ab_s
                                            )
                                            if ab_bm is None:
                                                ab_bm = (
                                                    bm_del_h._get_array_from_storage(
                                                        bm_p_s, ab_s
                                                    )
                                                )
                                            if ab_bm is not None:
                                                anc_set_bits = (
                                                    np.asarray(ab_bm, dtype=np.int64)
                                                    & SETTING_EXPLICIT_BIT
                                                )
                                            else:
                                                anc_set_bits = np.full(
                                                    np.asarray(bm_cur_s).shape,
                                                    SETTING_EXPLICIT_BIT,
                                                    dtype=np.int64,
                                                )
                                            _found_own_snap = True
                                            break
                                    if not _found_own_snap:
                                        for a_sim_s, ab_s in anc_as:
                                            if (
                                                eff_bn != sim_bn
                                                and br_sim_s is sim
                                                and ab_s == eff_bn
                                            ):
                                                # This branch's own private holder just
                                                # deleted `eff_bn`; never reload the
                                                # untouched ancestor simulation's holder
                                                # for `eff_bn`.
                                                continue
                                            a_set_h = (
                                                a_sim_s.get_holder(
                                                    "medicaid_ltss_setting"
                                                )
                                                if a_sim_s is not None
                                                else holder
                                            )
                                            a_bm_h = (
                                                a_sim_s.get_holder(
                                                    CARRY_SYNTH_BITMASK_VAR
                                                )
                                                if a_sim_s is not None
                                                else bm_del_h
                                            )
                                            if a_set_h is None:
                                                a_set_h = holder
                                            if a_bm_h is None:
                                                a_bm_h = bm_del_h
                                            if _branch_owns_stored_array(
                                                a_set_h, bm_p_s, ab_s
                                            ) or _branch_owns_stored_array(
                                                holder, bm_p_s, ab_s
                                            ):
                                                ab_bm = a_bm_h._get_array_from_storage(
                                                    bm_p_s, ab_s
                                                )
                                                if ab_bm is None:
                                                    ab_bm = bm_del_h._get_array_from_storage(
                                                        bm_p_s, ab_s
                                                    )
                                                if ab_bm is not None:
                                                    anc_set_bits = (
                                                        np.asarray(
                                                            ab_bm, dtype=np.int64
                                                        )
                                                        & SETTING_EXPLICIT_BIT
                                                    )
                                                else:
                                                    anc_set_bits = np.full(
                                                        np.asarray(bm_cur_s).shape,
                                                        SETTING_EXPLICIT_BIT,
                                                        dtype=np.int64,
                                                    )
                                                break
                                    bm_new_s = (
                                        np.asarray(bm_cur_s, dtype=np.int64)
                                        & ~SETTING_EXPLICIT_BIT
                                    ) | anc_set_bits
                                    if np.any(bm_new_s != 0):
                                        set_input(
                                            br_own_bm_h,
                                            bm_p_s,
                                            bm_new_s.astype(br_own_bm_h.variable.dtype),
                                            br_bn_s,
                                        )
                                    else:
                                        _delete_exact_bm_period(
                                            br_own_bm_h, bm_p_s, br_bn_s
                                        )

                                # Reconcile descendants/child BEFORE clearing
                                # `(sim, eff_bn)` so any descendant owning its
                                # own setting array can preserve/materialize its
                                # SETTING_EXPLICIT_BIT before eff_bn is removed.
                                eff_sim_s = sim
                                desc_targets_s = []
                                if eff_bn != sim_bn:
                                    desc_targets_s.append((sim, sim_bn))
                                q_s = list(
                                    (
                                        getattr(eff_sim_s, "branches", None) or {}
                                    ).values()
                                )
                                seen_ts = {id(eff_sim_s)}
                                while q_s:
                                    ds = q_s.pop(0)
                                    if id(ds) in seen_ts:
                                        continue
                                    seen_ts.add(id(ds))
                                    desc_targets_s.append(
                                        (ds, getattr(ds, "branch_name", "default"))
                                    )
                                    dbrs = getattr(ds, "branches", None)
                                    if isinstance(dbrs, dict):
                                        q_s.extend(dbrs.values())
                                targets_s = desc_targets_s + [(eff_sim_s, eff_bn)]
                                for t_sim_s, t_bn_s in targets_s:
                                    t_bm_h = (
                                        t_sim_s.get_holder(CARRY_SYNTH_BITMASK_VAR)
                                        if t_sim_s is not None
                                        else bm_del_h
                                    ) or bm_del_h
                                    t_set_h = (
                                        t_sim_s.get_holder("medicaid_ltss_setting")
                                        if t_sim_s is not None
                                        else holder
                                    ) or holder
                                    cand_bm_ps = set(
                                        t_bm_h.get_input_periods(branch_name=t_bn_s)
                                    )
                                    if t_bn_s != eff_bn:
                                        cand_bm_ps |= set(
                                            t_set_h.get_input_periods(
                                                branch_name=t_bn_s
                                            )
                                        )
                                    for bm_p in list(cand_bm_ps):
                                        if not _period_matches_delete(bm_p, p_obj):
                                            continue
                                        _reconcile_setting_bit_branch(
                                            t_sim_s, t_bn_s, bm_p
                                        )
                    if _should_invalidate_ltss(var_name, sim):
                        inv_del_p = (
                            None
                            if getattr(holder.variable, "definition_period", None)
                            == pe_periods.ETERNITY
                            else p_obj
                        )
                        _invalidate_ltss_dependents(
                            sim, inv_del_p, branch_name=eff_bn, trigger_var=var_name
                        )
                finally:
                    _IN_INVALIDATION.reset(inv_tok)
            return res

        delete_arrays_with_ltss_cleanup._cleans_ltss_mn_companion = True
        Holder.delete_arrays = delete_arrays_with_ltss_cleanup

    from policyengine_core.simulations.simulation import Simulation as CoreSimulation

    def _copy_ltss_sim_metadata(src_sim, dst_sim, force=False):
        if dst_sim is src_sim:
            return
        if not force and getattr(dst_sim, "_ltss_meta_initialized", False):
            return
        if hasattr(src_sim, "_ltss_explicit_companion_override_masks"):
            dst_sim._ltss_explicit_companion_override_masks = {
                key: np.array(mask, dtype=bool, copy=True)
                for key, mask in src_sim._ltss_explicit_companion_override_masks.items()
            }
        if (
            not getattr(src_sim, "_ltss_ever_computed", False)
            and not getattr(src_sim, "_ltss_has_any_input", False)
            and getattr(src_sim, "_ltss_synth_local", None) is None
            and getattr(src_sim, "_ltss_base_person_count", None) is None
            and getattr(src_sim, "parent_branch", None) is None
        ):
            dst_sim._ltss_meta_initialized = True
            return
        src_synth = getattr(src_sim, "_ltss_synth_local", None)
        if src_synth is None:
            cur_anc = getattr(src_sim, "parent_branch", None)
            seen_anc = {id(src_sim)}
            while cur_anc is not None and id(cur_anc) not in seen_anc:
                seen_anc.add(id(cur_anc))
                anc_s = getattr(cur_anc, "_ltss_synth_local", None)
                if anc_s is not None:
                    src_synth = anc_s
                    break
                cur_anc = getattr(cur_anc, "parent_branch", None)
        if src_synth is not None:
            dst_sim._ltss_synth_local = list(src_synth)
        base_n = getattr(src_sim, "_ltss_base_person_count", None)
        if base_n is not None:
            dst_sim._ltss_base_person_count = base_n
        if getattr(src_sim, "_ltss_ever_computed", False):
            dst_sim._ltss_ever_computed = True
        src_person = getattr(src_sim, "populations", {}).get("person")
        src_p_holders = (
            getattr(src_person, "_holders", None) if src_person is not None else None
        )
        if isinstance(src_p_holders, dict):
            for _si_v in (
                "medicaid_ltss_setting",
                "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
            ):
                src_sh = src_p_holders.get(_si_v)
                if src_sh is None:
                    continue
                src_rec = getattr(src_sh, "_ltss_set_inputs", None)
                if isinstance(src_rec, (set, frozenset)) and src_rec:
                    try:
                        dst_sh = dst_sim.get_holder(_si_v)
                        if dst_sh is not None:
                            dst_sh._ltss_set_inputs = frozenset(src_rec)
                    except Exception:
                        pass
            if force:
                src_ah = src_p_holders.get("is_ssi_aged_blind_disabled")
                src_pb = (
                    getattr(src_ah, "_ltss_post_build_inputs", None)
                    if src_ah is not None
                    else None
                )
                if isinstance(src_pb, set) and src_pb:
                    try:
                        dst_ah = dst_sim.get_holder("is_ssi_aged_blind_disabled")
                        if dst_ah is not None:
                            dst_ah._ltss_post_build_inputs = set(src_pb)
                    except Exception:
                        pass
        dst_sim._ltss_meta_initialized = True

    orig_get_branch = CoreSimulation.get_branch
    if not getattr(orig_get_branch, "_snapshots_ltss_carry_metadata", False):

        @wraps(orig_get_branch)
        def get_branch_with_ltss_snapshot(self, *args, **kwargs):
            branch = orig_get_branch(self, *args, **kwargs)
            _copy_ltss_sim_metadata(self, branch, force=False)
            return branch

        get_branch_with_ltss_snapshot._snapshots_ltss_carry_metadata = True
        CoreSimulation.get_branch = get_branch_with_ltss_snapshot

    orig_clone = getattr(CoreSimulation, "clone", None)
    if orig_clone is not None and not getattr(
        orig_clone, "_snapshots_ltss_carry_metadata", False
    ):

        @wraps(orig_clone)
        def clone_with_ltss_snapshot(self, *args, **kwargs):
            cloned = orig_clone(self, *args, **kwargs)
            _copy_ltss_sim_metadata(self, cloned, force=True)
            return cloned

        clone_with_ltss_snapshot._snapshots_ltss_carry_metadata = True
        CoreSimulation.clone = clone_with_ltss_snapshot

    orig_core_calc = CoreSimulation._calculate
    if not getattr(orig_core_calc, "_resolves_ltss_sparse_reformed_income", False):

        @wraps(orig_core_calc)
        def _calculate_with_sparse_reformed_income(self, variable_name, period=None):
            result = orig_core_calc(self, variable_name, period)
            if period is None:
                return result
            mk_var = SPARSE_EXPLICIT_MARKER_MAP.get(variable_name)
            if mk_var is None or mk_var not in self.tax_benefit_system.variables:
                return result
            bn = getattr(self, "branch_name", "default")
            mk_h = self.get_holder(mk_var)
            if mk_h is None:
                return result
            try:
                p_obj = pe_periods.period(period)
            except Exception:
                p_obj = period
            if p_obj not in set(mk_h.get_input_periods(branch_name=bn)):
                return result
            mk_arr = mk_h.get_array(p_obj, branch_name=bn)
            if mk_arr is None:
                return result
            exp_mask = np.asarray(mk_arr, dtype=bool)
            if np.all(exp_mask):
                return result
            key = (variable_name, _canon_period_str(period))
            in_flight = getattr(self, "_ltss_sparse_reformed_in_flight", None)
            if in_flight is None:
                in_flight = set()
                self._ltss_sparse_reformed_in_flight = in_flight
            if key in in_flight:
                return result
            variable = self.tax_benefit_system.variables.get(variable_name)
            if variable is None or (
                variable_name not in SPARSE_ALWAYS_FORMULA_VARS
                and not _is_var_reformed(
                    self.tax_benefit_system, variable_name, period_obj=period
                )
            ):
                return result
            in_flight.add(key)
            try:
                res_arr = np.asarray(result)
                n_total = res_arr.shape[0]
                if exp_mask.shape[0] != n_total:
                    if exp_mask.shape[0] > 0 and n_total % exp_mask.shape[0] == 0:
                        exp_mask = np.tile(exp_mask, n_total // exp_mask.shape[0])
                    else:
                        return result
                population = self.get_variable_population(variable_name)
                holder_sr = population.get_holder(variable_name)
                has_exact_input = (
                    holder_sr is not None
                    and p_obj in holder_sr.get_input_periods(branch_name=bn)
                )
                if (
                    variable.is_neutralized
                    or ltss_is_abolished(
                        variable, p_obj, self.tax_benefit_system.parameters
                    )
                    or (
                        has_exact_input
                        and ltss_is_abolished(
                            variable,
                            p_obj,
                            self.tax_benefit_system.parameters,
                            exact_input=True,
                        )
                    )
                ):
                    return result
                from policyengine_core.simulations.simulation import _formula_simulation

                defined_mask = None
                if variable.defined_for is not None:
                    defined_for_variable = self.tax_benefit_system.get_variable(
                        variable.defined_for
                    )
                    if defined_for_variable is not None:
                        variable.check_defined_for_variable(defined_for_variable)
                    defined_mask = (
                        self.calculate(
                            variable.defined_for, period, map_to=variable.entity.key
                        )
                        > 0
                    )
                    if np.all(~defined_mask):
                        fb_cast = self._cast_formula_result(
                            holder_sr.default_array(), variable
                        )
                        return np.where(exp_mask, res_arr, fb_cast)
                tok = _formula_simulation.set(self)
                try:
                    fb_raw = self._run_formula(variable, population, period)
                finally:
                    _formula_simulation.reset(tok)
                if fb_raw is None:
                    return result
                if defined_mask is not None:
                    fb_raw = np.where(defined_mask, fb_raw, variable.default_value)
                fb_cast = self._cast_formula_result(fb_raw, variable)
                return np.where(exp_mask, res_arr, fb_cast)
            finally:
                in_flight.discard(key)

        _calculate_with_sparse_reformed_income._resolves_ltss_sparse_reformed_income = (
            True
        )
        CoreSimulation._calculate = _calculate_with_sparse_reformed_income


def ltss_is_hospital_inpatient_at(person, period, parameters):
    """Return effective acute-hospital inpatient flags for ``period``.

    Honors variable abolition/neutralization/deletion/expiration (returning
    ``False`` even if Core carries a prior input past ``end``) and overlays
    multi-month hospital spans onto rows without an explicit single-month value,
    using Holder-backed ``CARRY_SYNTH_BITMASK_VAR`` (``HOSP_EXPLICIT_BIT``) so
    branch forks, axes, and dump/restore preserve row-level provenance.
    """
    sim = getattr(person, "simulation", None)
    if sim is None:
        return np.asarray(
            person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
        )
    bn = getattr(sim, "branch_name", "default")
    hv = sim.tax_benefit_system.variables.get("medicaid_ltss_is_hospital_inpatient")
    h_ab = False
    try:
        ab_p = parameters(period).gov.abolitions
        h_ab = "medicaid_ltss_is_hospital_inpatient" in ab_p and bool(
            ab_p["medicaid_ltss_is_hospital_inpatient"]
        )
    except Exception:
        pass
    h_end = getattr(hv, "end", None) if hv is not None else None
    if (
        hv is None
        or h_ab
        or getattr(hv, "is_neutralized", False)
        or getattr(hv, "is_deleted", False)
        or (h_end is not None and str(h_end) < str(period.start))
    ):
        return np.zeros(person.count, dtype=bool)
    res = np.asarray(person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool)
    hh = sim.get_holder("medicaid_ltss_is_hospital_inpatient")
    if hh is None:
        return res
    h_in = set(hh.get_input_periods(branch_name=bn)) & set(
        hh.get_known_periods(branch_name=bn)
    )
    hv_has_calc = (
        hv.get_formula(period) is not None
        or bool(getattr(hv, "adds", None))
        or bool(getattr(hv, "subtracts", None))
    )
    if not hv_has_calc and period not in h_in and period.this_year not in h_in:
        _h_state = person.household("state_code", period)
        _h_states = _h_state.possible_values
        _h_carry_state = (_h_state == _h_states.NJ) | (_h_state == _h_states.CO)
        res = np.where(_h_carry_state, res, False)
    spans = [
        hp
        for hp in h_in
        if (hp.unit != pe_periods.MONTH or hp.size != 1) and hp.contains(period)
    ]
    if not spans:
        return res
    n_p = person.count
    # Check Holder-backed exact-month bitmask first (survives forks, axes, restore).
    exact_mask = None
    if period in h_in:
        if CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables:
            mask_h = sim.get_holder(CARRY_SYNTH_BITMASK_VAR)
            if mask_h is not None and period in set(
                mask_h.get_known_periods(branch_name=bn)
            ):
                m_arr = mask_h.get_array(period, branch_name=bn)
                if m_arr is not None:
                    exact_mask = (
                        np.asarray(m_arr, dtype=np.int64) & HOSP_EXPLICIT_BIT
                    ) != 0
        if exact_mask is None:
            # Fallback for callers that bypassed preprocess_ltss_mn_inputs.
            sit = getattr(sim, "situation_input", None)
            sit_p = sit.get("people", {}) if isinstance(sit, dict) else {}
            pids = list(getattr(person, "ids", ()))
            if len(pids) == n_p and sit_p:
                raw_def = getattr(sim, "default_input_period", None)
                def_p = None
                if raw_def is not None:
                    try:
                        def_p = pe_periods.period(str(raw_def))
                    except Exception:
                        def_p = None
                bkeys = list(sit_p.keys())
                nb = len(bkeys)
                is_ax = (
                    nb > 0
                    and n_p >= nb
                    and n_p % nb == 0
                    and all(pids[i] == f"{bkeys[i % nb]}{i // nb}" for i in range(n_p))
                )
                rmask = np.zeros(n_p, dtype=bool)
                any_found = False
                for idx, pid in enumerate(pids):
                    opid = bkeys[idx % nb] if is_ax else pid
                    pd = sit_p.get(opid)
                    if (
                        isinstance(pd, dict)
                        and "medicaid_ltss_is_hospital_inpatient" in pd
                    ):
                        vin = pd.get("medicaid_ltss_is_hospital_inpatient")
                        if isinstance(vin, dict):
                            for k_str, val in vin.items():
                                if val is None:
                                    continue
                                try:
                                    if pe_periods.period(str(k_str)) == period:
                                        rmask[idx] = True
                                        any_found = True
                                        break
                                except Exception:
                                    continue
                        elif vin is not None and def_p is not None and def_p == period:
                            rmask[idx] = True
                            any_found = True
                axes_in = sit.get("axes") if isinstance(sit, dict) else None
                if isinstance(axes_in, (list, tuple)) and nb > 0:
                    for ax_g in axes_in:
                        if not isinstance(ax_g, (list, tuple)):
                            continue
                        for ax in ax_g:
                            if (
                                isinstance(ax, dict)
                                and ax.get("name")
                                == "medicaid_ltss_is_hospital_inpatient"
                            ):
                                try:
                                    ap = pe_periods.period(
                                        str(ax.get("period") or raw_def)
                                    )
                                except Exception:
                                    ap = None
                                if ap == period:
                                    ai = int(ax.get("index", 0))
                                    if 0 <= ai < nb:
                                        rmask[ai::nb] = True
                                        any_found = True
                exact_mask = rmask if any_found else np.ones(n_p, dtype=bool)
            else:
                exact_mask = np.ones(n_p, dtype=bool)
    else:
        exact_mask = np.zeros(n_p, dtype=bool)
    for hp in spans:
        h_arr = hh.get_array(hp, branch_name=bn)
        if h_arr is not None:
            res = np.where(~exact_mask, res | np.asarray(h_arr, dtype=bool), res)
    return res


def ltss_setting_at(person, period):
    """Return medicaid_ltss_setting at `period` with row-aware covering-span overlay.

    When one person has an exact-month input (e.g. peer's `2026-06: HCBS`) while
    another person has a multi-month covering span (`month:2026-06:2: INSTITUTIONAL`),
    Core's `person("medicaid_ltss_setting", period)` reads only the exact-month
    array and drops the covering-span resident to UNKNOWN. Overlay covering spans
    from longest to shortest (exact month last) using per-row explicitness (including
    `SETTING_EXPLICIT_BIT` across dump/restore) while leaving reformed/declarative
    settings untouched.
    """
    from policyengine_core.enums import EnumArray

    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    sim = getattr(person, "simulation", None)
    if sim is None:
        return setting
    bn = getattr(sim, "branch_name", "default")
    set_v = sim.tax_benefit_system.variables.get("medicaid_ltss_setting")
    set_h = person.get_holder("medicaid_ltss_setting")
    set_abol = False
    try:
        ab_node = sim.tax_benefit_system.parameters(period).gov.abolitions
        set_abol = "medicaid_ltss_setting" in ab_node and bool(
            ab_node["medicaid_ltss_setting"]
        )
    except Exception:
        pass
    set_end = getattr(set_v, "end", None) if set_v is not None else None
    if (
        set_h is None
        or set_v is None
        or set_abol
        or getattr(set_v, "is_neutralized", False)
        or getattr(set_v, "is_deleted", False)
        or (set_end is not None and str(set_end) < str(period.start))
        or getattr(set_v, "adds", None)
        or getattr(set_v, "subtracts", None)
        or set_v.get_formula(period) is not None
    ):
        return setting
    set_in_ps = [
        pp
        for pp in (
            set(set_h.get_input_periods(branch_name=bn))
            & set(set_h.get_known_periods(branch_name=bn))
        )
        if pp.contains(period)
    ]
    if len(set_in_ps) <= 1 and (not set_in_ps or set_in_ps[0] == period):
        return setting
    set_in_ps.sort(
        key=lambda pp: (
            pp.start,
            -(
                (pp.stop.date - pp.start.date).days
                if hasattr(pp.stop, "date") and hasattr(pp.start, "date")
                else 0
            ),
            str(pp),
        ),
    )
    out_sc = np.array(setting, copy=True)
    n_p = person.count
    sit = getattr(sim, "situation_input", None)
    if not isinstance(sit, dict):
        sit = getattr(sim, "_ltss_builder_input", None)
    sit_ppl = sit.get("people", {}) if isinstance(sit, dict) else {}
    pids = list(getattr(person, "ids", ()))
    bm_h = (
        person.get_holder(CARRY_SYNTH_BITMASK_VAR)
        if CARRY_SYNTH_BITMASK_VAR in sim.tax_benefit_system.variables
        else None
    )
    raw_def = (
        getattr(sim, "default_input_period", None)
        or getattr(sim, "_ltss_builder_default_period", None)
        or getattr(sim, "default_calculation_period", None)
    )
    def_p = None
    if raw_def is not None:
        try:
            def_p = pe_periods.period(str(raw_def))
        except Exception:
            def_p = None
    rec_set = getattr(set_h, "_ltss_set_inputs", None)
    anc_b = list(set_h._readable_branches(bn))
    for pp in set_in_ps:
        arr_pp = set_h.get_array(pp, branch_name=bn)
        if arr_pp is None:
            continue
        exp_pp = None
        if any(
            ab != "default" and set_h._get_array_from_storage(pp, ab) is not None
            for ab in anc_b
        ) or (rec_set and any((ab, pp) in rec_set for ab in anc_b)):
            exp_pp = np.ones(n_p, dtype=bool)
        elif len(pids) == n_p and sit_ppl:
            bkeys = list(sit_ppl.keys())
            nb = len(bkeys)
            is_ax = (
                nb > 0
                and n_p >= nb
                and n_p % nb == 0
                and all(pids[i] == f"{bkeys[i % nb]}{i // nb}" for i in range(n_p))
            )
            rm = np.zeros(n_p, dtype=bool)
            af = False
            for idx, pid in enumerate(pids):
                opid = bkeys[idx % nb] if is_ax else pid
                pd = sit_ppl.get(opid)
                if not isinstance(pd, dict) or "medicaid_ltss_setting" not in pd:
                    continue
                vin = pd.get("medicaid_ltss_setting")
                if vin is None:
                    continue
                if isinstance(vin, dict):
                    for ks, vv in vin.items():
                        if vv is None:
                            continue
                        try:
                            if pe_periods.period(str(ks)) == pp:
                                rm[idx] = True
                                af = True
                                break
                        except Exception:
                            continue
                elif def_p is not None and def_p == pp:
                    rm[idx] = True
                    af = True
            axes_in = sit.get("axes") if isinstance(sit, dict) else None
            if isinstance(axes_in, (list, tuple)) and nb > 0:
                for ax_g in axes_in:
                    if not isinstance(ax_g, (list, tuple)):
                        continue
                    for ax in ax_g:
                        if (
                            isinstance(ax, dict)
                            and ax.get("name") == "medicaid_ltss_setting"
                        ):
                            try:
                                ap = pe_periods.period(str(ax.get("period") or raw_def))
                            except Exception:
                                ap = None
                            if ap == pp:
                                ai = int(ax.get("index", 0))
                                if 0 <= ai < nb:
                                    rm[ai::nb] = True
                                    af = True
            exp_pp = rm if af else np.ones(n_p, dtype=bool)
        else:
            non_unk = np.asarray(arr_pp) != settings.UNKNOWN.index
            if bm_h is not None:
                owner_ab = next(
                    (
                        ab
                        for ab in anc_b
                        if set_h._get_array_from_storage(pp, ab) is not None
                    ),
                    None,
                )
                bm_arr = (
                    bm_h._get_array_from_storage(pp, owner_ab)
                    if owner_ab is not None
                    else bm_h.get_array(pp, branch_name=bn)
                )
                if bm_arr is not None:
                    exp_pp = non_unk | (
                        (np.asarray(bm_arr, dtype=np.int64) & SETTING_EXPLICIT_BIT) != 0
                    )
            if exp_pp is None:
                exp_pp = non_unk
        out_sc = np.where(exp_pp, np.asarray(arr_pp), out_sc)
    return EnumArray(out_sc, settings)
