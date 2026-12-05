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

_IN_BUILDER_LOAD = ContextVar("_ltss_mn_in_builder_load", default=False)

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income": (
        "medicaid_ltss_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_gross_unearned_income_override": (
        "medicaid_ltss_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income": (
        "medicaid_ltss_gross_earned_income_precision_residual"
    ),
    "medicaid_ltss_gross_earned_income_override": (
        "medicaid_ltss_gross_earned_income_precision_residual"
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

_IN_INVALIDATION = ContextVar("_ltss_mn_in_invalidation", default=False)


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


def preprocess_ltss_mn_situation(
    situation, default_period=None, tax_benefit_system=None
):
    """Preprocess LTSS MN inputs before SimulationBuilder casts floats to float32.

    1. Redirect explicit per-person medicaid_ltss_countable_income (and baseline
       gross unearned/earned income inputs and axes) into *_override for each
       period where the target variable is unreformed so Core does not skip the
       derived formula for non-overridden rows in mixed-person simulations.
    2. Compute float64-minus-float32 precision residuals for currency inputs so
       cent-exact thresholds above $131,072 are preserved automatically.
    3. Record per-person explicit markers for cost_of_care, student attendance,
       monthly_age, age, resources, CSRA, and countable income (including axes)
       to guarantee row isolation.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation

    _REDIRECT_MAP = {
        COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_OVERRIDE_VAR,
        GROSS_U_VAR: GROSS_U_OVERRIDE_VAR,
        GROSS_E_VAR: GROSS_E_OVERRIDE_VAR,
        CSRA_VAR: CSRA_OVERRIDE_VAR,
    }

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
                return build_from_entities(self, *args, **kwargs)
            finally:
                _IN_BUILDER_LOAD.reset(token)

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

    def _iter_branch_and_descendants(target_sim):
        stack = [target_sim]
        seen = set()
        while stack:
            cur = stack.pop()
            if id(cur) in seen:
                continue
            seen.add(id(cur))
            yield cur
            branches = getattr(cur, "branches", None)
            if isinstance(branches, dict):
                stack.extend(branches.values())

    def _note_ltss_derived_write(holder):
        sim = getattr(holder, "simulation", None)
        if sim is None:
            return
        sim._ltss_derived_cache_epoch = getattr(sim, "_ltss_derived_cache_epoch", 0) + 1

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

    orig_holder_set = getattr(Holder, "_set", None)
    if orig_holder_set is not None and not getattr(
        orig_holder_set, "_tracks_ltss_derived_cache", False
    ):

        @wraps(orig_holder_set)
        def holder_set_tracking_ltss(holder, *args, **kwargs):
            derived = kwargs.get("derived", args[4] if len(args) > 4 else False)
            if derived:
                _note_ltss_derived_write(holder)
            return orig_holder_set(holder, *args, **kwargs)

        holder_set_tracking_ltss._tracks_ltss_derived_cache = True
        Holder._set = holder_set_tracking_ltss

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
        # Always scope strictly to `sim` (never walk into existing child
        # branches on parent writes, preserving child branch snapshots & cached
        # values per PolicyEngine Core's branch isolation contract).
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
                if residual.ndim == 0:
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
                            np.asarray(prev_r), residual, equal_nan=True
                        ):
                            res_already_same = True
                        elif prev_r is None and np.all(residual == 0.0):
                            res_already_same = True
                        else:
                            is_noop_write = False
                except Exception:
                    is_noop_write = False
        result = set_input(
            holder,
            period,
            norm_scalar_arr if norm_scalar_arr is not None else array,
            branch_name,
        )
        if residual is not None and not res_already_same:
            if sim is not None and res_name in sim.tax_benefit_system.variables:
                res_holder = sim.get_holder(res_name)
                if not res_holder.variable.is_neutralized:
                    set_input(res_holder, period, residual, branch_name)
        if (
            var_name in (COUNTABLE_INCOME_VAR, GROSS_U_VAR, GROSS_E_VAR, CSRA_VAR)
            and not in_builder
            and not holder.variable.is_neutralized
            and not (
                var_name == CSRA_VAR
                and p_norm is not None
                and str(p_norm.start) < "2026-01-01"
            )
        ):
            ov_name = {
                COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_OVERRIDE_VAR,
                GROSS_U_VAR: GROSS_U_OVERRIDE_VAR,
                GROSS_E_VAR: GROSS_E_OVERRIDE_VAR,
                CSRA_VAR: CSRA_OVERRIDE_VAR,
            }[var_name]
            if sim is not None and ov_name in sim.tax_benefit_system.variables:
                try:
                    arr64 = _to_float64_array(array)
                except (TypeError, ValueError, OverflowError, SyntaxError):
                    arr64 = None
                if arr64 is not None:
                    ov_holder = sim.get_holder(ov_name)
                    if not ov_holder.variable.is_neutralized:
                        ov_new = arr64.astype(np.float32)
                        if ov_new.ndim == 0:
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
                        ov_already_same = False
                        if is_noop_write:
                            try:
                                prev_ov = ov_holder.get_array(
                                    p_norm if p_norm is not None else period,
                                    branch_name=branch_name,
                                )
                                if prev_ov is not None and np.array_equal(
                                    np.asarray(prev_ov), ov_new, equal_nan=True
                                ):
                                    ov_already_same = True
                                else:
                                    is_noop_write = False
                            except Exception:
                                is_noop_write = False
                        if not ov_already_same:
                            set_input(ov_holder, period, ov_new, branch_name)
                        ov_res_name = PRECISION_RESIDUAL_MAP.get(ov_name)
                        if (
                            ov_res_name is not None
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
        m_var = _ALL_MARKER_MAP.get(var_name)
        if m_var is not None and not in_builder and not holder.variable.is_neutralized:
            if sim is not None and m_var in sim.tax_benefit_system.variables:
                sm_holder = sim.get_holder(m_var)
                if not sm_holder.variable.is_neutralized:
                    arr_in = np.asarray(array)
                    if arr_in.ndim > 0:
                        m_val = np.ones(arr_in.shape, dtype=bool)
                    elif norm_scalar_arr is not None:
                        m_val = np.ones(norm_scalar_arr.shape, dtype=bool)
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
            result = delete_arrays(holder, period, *args, **kwargs)
            if _IN_INVALIDATION.get():
                return result
            var_name = holder.variable.name
            sim = getattr(holder, "simulation", None)
            if sim is None:
                return result
            cleanup_vars = []
            if var_name == COUNTABLE_INCOME_VAR:
                cleanup_vars.append(COUNTABLE_INCOME_OVERRIDE_VAR)
            elif var_name == GROSS_U_VAR:
                cleanup_vars.append(GROSS_U_OVERRIDE_VAR)
            elif var_name == GROSS_E_VAR:
                cleanup_vars.append(GROSS_E_OVERRIDE_VAR)
            elif var_name == CSRA_VAR:
                cleanup_vars.append(CSRA_OVERRIDE_VAR)
            if var_name in _ALL_MARKER_MAP:
                cleanup_vars.append(_ALL_MARKER_MAP[var_name])
            if var_name in PRECISION_RESIDUAL_MAP:
                cleanup_vars.append(PRECISION_RESIDUAL_MAP[var_name])
            bn = kwargs.get(
                "branch_name",
                args[0] if args else getattr(sim, "branch_name", "default"),
            )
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
