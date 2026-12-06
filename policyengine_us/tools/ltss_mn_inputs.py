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
_LTSS_RATE_SEQ = 0

PRECISION_RESIDUAL_MAP = {
    "medicaid_ltss_reported_gross_unearned_income": (
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ),
    "medicaid_ltss_reported_gross_earned_income": (
        "medicaid_ltss_reported_gross_earned_income_precision_residual"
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
    "medicaid_ltss_incurred_facility_care_expenses": (
        "medicaid_ltss_incurred_facility_care_expenses_precision_residual"
    ),
    "nh_medicaid_ltss_prior_unused_medical_expenses": (
        "nh_medicaid_ltss_prior_unused_medical_expenses_precision_residual"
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
    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
    ),
    "ca_medicaid_ltss_couple_countable_resources_at_application": (
        "ca_medicaid_ltss_couple_countable_resources_at_application_precision_residual"
    ),
    "medicaid_ltss_csra": "medicaid_ltss_csra_precision_residual",
    "medicaid_ltss_csra_override": "medicaid_ltss_csra_precision_residual",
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
    "ca_medicaid_ltss_home_assessed_value": (
        "ca_medicaid_ltss_home_assessed_value_precision_residual"
    ),
    "wi_medicaid_ltss_notified_deductible_amount": (
        "wi_medicaid_ltss_notified_deductible_amount_precision_residual"
    ),
    "ct_medicaid_ltss_private_pay_facility_rate": (
        "ct_medicaid_ltss_private_pay_facility_rate_precision_residual"
    ),
    "il_medicaid_ltss_private_pay_facility_rate": (
        "il_medicaid_ltss_private_pay_facility_rate_precision_residual"
    ),
    "me_medicaid_ltss_private_pay_facility_rate": (
        "me_medicaid_ltss_private_pay_facility_rate_precision_residual"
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
HOME_MV_VAR = "medicaid_ltss_home_market_value"
HOME_MV_MARKER_VAR = "medicaid_ltss_home_market_value_explicit_marker"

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
    HOME_MV_VAR: HOME_MV_MARKER_VAR,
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
        eff_age = np.where(row_has_ma, ma_arr, ann_age)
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
    from policyengine_core.simulations import Simulation as _CoreSimBr

    _orig_get_branch = getattr(_CoreSimBr, "get_branch", None)
    if callable(_orig_get_branch) and not getattr(
        _orig_get_branch, "_stamps_ltss_rate_seq", False
    ):

        @wraps(_orig_get_branch)
        def _wrapped_get_branch(self, *args, **kwargs):
            br = _orig_get_branch(self, *args, **kwargs)
            if br is not None:
                _br_nm = getattr(br, "branch_name", None)
                if getattr(br, "_ltss_rate_branch_owner", None) != _br_nm:
                    br._ltss_rate_branch_seq = _LTSS_RATE_SEQ
                    br._ltss_rate_branch_owner = _br_nm
            return br

        _wrapped_get_branch._stamps_ltss_rate_seq = True
        _CoreSimBr.get_branch = _wrapped_get_branch

    build_from_entities = SimulationBuilder.build_from_entities
    if not getattr(build_from_entities, "_tracks_ltss_mn_builder_load", False):

        @wraps(build_from_entities)
        def wrapped_build_from_entities(self, *args, **kwargs):
            token = _IN_BUILDER_LOAD.set(True)
            try:
                sim_out = build_from_entities(self, *args, **kwargs)
            finally:
                _IN_BUILDER_LOAD.reset(token)
            try:
                in_dict = (
                    args[1]
                    if len(args) > 1 and isinstance(args[1], dict)
                    else kwargs.get("input_dict")
                )
                if sim_out is not None and isinstance(in_dict, dict):
                    sim_out._ltss_builder_input = in_dict
                    sim_out._ltss_input_dict = in_dict
                    sim_out._ltss_builder_default_period = getattr(
                        self, "default_period", None
                    )
                    ppl_d = in_dict.get("people")
                    if isinstance(ppl_d, dict):
                        sim_out._ltss_base_person_count = len(ppl_d)
            except Exception:
                pass
            return sim_out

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
        if (
            not in_builder
            and not _IN_INVALIDATION.get()
            and var_name == "nh_medicaid_ltss_monthly_facility_rate"
            and sim is not None
        ):
            try:
                _p_rt = (
                    period
                    if isinstance(period, pe_periods.Period)
                    else pe_periods.period(period)
                )
                # Store copy-on-write on the simulation keyed by (branch_name, period)
                # mapped to a tuple of monotonic write sequences so parent runtime writes
                # made AFTER a branch was created never leak into pre-existing branches,
                # while a second parent write never erases an earlier pre-branch write
                # that the branch already inherited.
                global _LTSS_RATE_SEQ
                _LTSS_RATE_SEQ += 1
                _prev_rt = getattr(sim, "_ltss_runtime_rate_periods", None)
                _new_rt = dict(_prev_rt) if isinstance(_prev_rt, dict) else {}
                _existing_seqs = _new_rt.get((branch_name, _p_rt))
                if isinstance(_existing_seqs, tuple):
                    _new_rt[(branch_name, _p_rt)] = _existing_seqs + (_LTSS_RATE_SEQ,)
                elif _existing_seqs is not None:
                    _new_rt[(branch_name, _p_rt)] = (_existing_seqs, _LTSS_RATE_SEQ)
                else:
                    _new_rt[(branch_name, _p_rt)] = (_LTSS_RATE_SEQ,)
                sim._ltss_runtime_rate_periods = _new_rt
            except Exception:
                pass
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


def _b14_recover_cents(values):
    arr32 = np.asarray(values, dtype=np.float32)
    arr64 = arr32.astype(np.float64)
    rounded = np.round(arr64, 2)
    half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
    return np.where(
        (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
        rounded,
        arr64,
    )


def compute_il_spenddown_excess64(person, period, parameters):
    """Compute Illinois per-payment cents-truncated income & monthly spenddown excess.

    Under 89 Ill. Adm. Code §§ 120.330(c) and 120.360(e), cents are dropped
    from EACH individual payment before totaling, earned and unearned are
    truncated independently (so wage cents never leak into unearned), then
    the AABD earned-income exemption ($20 + 1/2 of next $60 for aged/disabled;
    $85 + 1/2 remainder for blind) and $25 standard AABD exemption apply.
    """
    MONTHS_IN_YEAR = 12.0

    year = period.this_year
    sim = getattr(person, "simulation", None)
    tbs_vars = sim.tax_benefit_system.variables if sim is not None else {}
    bn = getattr(sim, "branch_name", "default") if sim is not None else "default"
    p_il = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial.il

    def _is_unmodified_leaf_base(var_name):
        if sim is None:
            return False
        holder = person.get_holder(var_name)
        if holder is not None and year in holder.get_input_periods(branch_name=bn):
            return False
        from policyengine_us.system import system as _baseline_system

        v_obj = tbs_vars.get(var_name)
        b_obj = _baseline_system.variables.get(var_name)
        if v_obj is None or b_obj is None:
            return False
        if getattr(v_obj, "is_neutralized", False) or getattr(
            v_obj, "is_deleted", False
        ):
            return False
        try:
            ab = parameters(year).gov.abolitions
            if var_name in ab and bool(ab[var_name]):
                return False
        except Exception:
            pass
        return (
            v_obj.get_formula(year) is None
            and getattr(v_obj, "adds", None) == getattr(b_obj, "adds", None)
            and not getattr(v_obj, "subtracts", None)
            and getattr(v_obj, "defined_for", None)
            == getattr(b_obj, "defined_for", None)
        )

    def _sum_truncated_leaves(var_name):
        if var_name not in tbs_vars:
            val_p = float(sim.tax_benefit_system.parameters.get_child(var_name)(year))
            return np.full(
                person.count,
                np.floor(max(val_p, 0.0) / float(MONTHS_IN_YEAR) + 1e-9),
                dtype=np.float64,
            )
        if _is_unmodified_leaf_base(var_name):
            adds_list = getattr(tbs_vars.get(var_name), "adds", None)
            if adds_list and isinstance(adds_list, (list, tuple)):
                tot = np.zeros(person.count, dtype=np.float64)
                for sub_name in adds_list:
                    tot = tot + _sum_truncated_leaves(sub_name)
                return tot
        val_yr = _b14_recover_cents(person(var_name, year))


def resolve_b14_ssdi_monthly_override(person, period, year, sim, bn):
    """Resolve per-row explicit non-calendar/monthly SSDI overrides at ``period``.

    Distinguishes an explicit monthly ``0`` (e.g. ``{"2026-07": 0}`` or
    ``{"2026-08": 0, ...}``) from Core's zero-fill for an unrelated person in
    the same simulation who only supplied annual ``social_security_disability``.
    """
    n_p = person.count
    cov = np.zeros(n_p, dtype=bool)
    mo_val = np.zeros(n_p, dtype=np.float64)
    if sim is None:
        return cov, mo_val
    ssdi_h = person.get_holder("social_security_disability")
    if ssdi_h is None:
        return cov, mo_val
    from policyengine_us.tools.social_security_inputs import (
        _physical_periods,
        _physical_value,
        _source_branches,
    )

    try:
        src_branches = _source_branches(sim, bn)
    except Exception:
        src_branches = (bn,)
    phys_ps = set(_physical_periods(ssdi_h)) | set(
        ssdi_h.get_input_periods(branch_name=bn)
    )
    cand_ps = [
        p_in
        for p_in in phys_ps
        if not (p_in.unit == pe_periods.YEAR and p_in.start == year.start)
        and p_in.start <= period.start
        and p_in.stop >= period.stop
    ]
    if not cand_ps:
        return cov, mo_val
    # Apply broader spans first, then more specific (shorter / later-start) spans.
    cand_ps.sort(
        key=lambda p_in: (
            -(
                (p_in.stop.date - p_in.start.date).days
                if hasattr(p_in.stop, "date") and hasattr(p_in.start, "date")
                else 0
            ),
            p_in.start,
            str(p_in),
        )
    )
    sit = getattr(sim, "situation_input", None)
    if not isinstance(sit, dict):
        sit = getattr(sim, "_ltss_builder_input", None)
    sit_ppl = sit.get("people", {}) if isinstance(sit, dict) else {}
    pids = list(getattr(person, "ids", ()))
    nb = int(getattr(sim, "_ltss_base_person_count", 0) or 0)
    sit_vals = list(sit_ppl.values())
    use_mod = nb > 0 and nb == len(sit_vals) and n_p % nb == 0

    def _row_explicit_ssdi_for(p_in):
        if not sit_ppl or len(pids) != n_p:
            return np.ones(n_p, dtype=bool)
        rmask = np.zeros(n_p, dtype=bool)
        any_key = False
        for idx, pid in enumerate(pids):
            pdata = sit_ppl.get(pid)
            if pdata is None and use_mod:
                pdata = sit_vals[idx % nb]
            if not isinstance(pdata, dict) or "social_security_disability" not in pdata:
                continue
            raw_v = pdata.get("social_security_disability")
            if not isinstance(raw_v, dict):
                continue
            for rk, rv in raw_v.items():
                if rv is None:
                    continue
                try:
                    pk = pe_periods.period(str(rk))
                except Exception:
                    continue
                if pk.unit == pe_periods.YEAR and pk.start == year.start:
                    continue
                if pk == p_in or (
                    pk.start == p_in.start
                    and pk.start <= period.start
                    and pk.stop >= period.stop
                ):
                    rmask[idx] = True
                    any_key = True
                    break
        if any_key:
            return rmask
        ss_rt = getattr(sim, "_ltss_ss_set_inputs", None)
        if isinstance(ss_rt, set) and any(
            v == "social_security_disability" and rp == p_in for _b, v, rp in ss_rt
        ):
            return np.ones(n_p, dtype=bool)
        return rmask

    for p_in in cand_ps:
        val_obj = _physical_value(ssdi_h, p_in, src_branches)
        arr = val_obj.array if val_obj is not None else None
        if arr is None:
            arr = ssdi_h.get_array(p_in, branch_name=bn)
        if arr is None:
            continue
        arr64 = _b14_recover_cents(arr)
        row_m = _row_explicit_ssdi_for(p_in) | (arr64 > 0.0)
        if np.any(row_m):
            mo_val = np.where(row_m, np.maximum(arr64, 0.0), mo_val)
            cov |= row_m
    return cov, mo_val


def _b14_ind_res_row64(person, period, sim, bn):
    """Select per-row individual countable resources without letting a separate
    aggregate ``medicaid_ltss_countable_resources`` overwrite an explicitly
    supplied ``$0`` in ``medicaid_ltss_individual_countable_resources``.
    """
    ind_r = _b14_recover_cents(
        np.maximum(person("medicaid_ltss_individual_countable_resources", period), 0.0)
    )
    dir_r = _b14_recover_cents(
        np.maximum(person("medicaid_ltss_countable_resources", period), 0.0)
    )
    n_p = person.count
    ind_row_exp = ind_r > 0.0
    if sim is not None:
        ind_h = person.get_holder("medicaid_ltss_individual_countable_resources")
        ind_in_ps = (
            set(ind_h.get_input_periods(branch_name=bn)) if ind_h is not None else set()
        )
        if any(
            pp == period or (pp.start <= period.start and pp.stop >= period.stop)
            for pp in ind_in_ps
        ):
            sit = getattr(sim, "situation_input", None)
            if not isinstance(sit, dict):
                sit = getattr(sim, "_ltss_builder_input", None)
            sit_ppl = sit.get("people", {}) if isinstance(sit, dict) else {}
            pids = list(getattr(person, "ids", ()))
            nb = int(getattr(sim, "_ltss_base_person_count", 0) or 0)
            sit_vals = list(sit_ppl.values())
            use_mod = nb > 0 and nb == len(sit_vals) and n_p % nb == 0
            raw_def = (
                getattr(sim, "default_input_period", None)
                or getattr(sim, "_ltss_builder_default_period", None)
                or getattr(sim, "default_calculation_period", None)
            )
            try:
                def_p = pe_periods.period(str(raw_def)) if raw_def is not None else None
            except Exception:
                def_p = None
            if len(pids) == n_p and sit_ppl:
                any_k = False
                for idx, pid in enumerate(pids):
                    pdata = sit_ppl.get(pid)
                    if pdata is None and use_mod:
                        pdata = sit_vals[idx % nb]
                    if (
                        not isinstance(pdata, dict)
                        or "medicaid_ltss_individual_countable_resources" not in pdata
                    ):
                        continue
                    rv = pdata.get("medicaid_ltss_individual_countable_resources")
                    if rv is None:
                        continue
                    if isinstance(rv, dict):
                        for rk, rval in rv.items():
                            if rval is None:
                                continue
                            try:
                                pk = pe_periods.period(str(rk))
                            except Exception:
                                continue
                            if pk == period or (
                                pk.start <= period.start and pk.stop >= period.stop
                            ):
                                ind_row_exp[idx] = True
                                any_k = True
                                break
                    elif def_p is None or (
                        def_p == period
                        or (def_p.start <= period.start and def_p.stop >= period.stop)
                    ):
                        ind_row_exp[idx] = True
                        any_k = True
                if not any_k and not ind_in_ps:
                    ind_row_exp[:] = False
            else:
                ind_row_exp[:] = True
    cr_h = (
        person.get_holder("medicaid_ltss_countable_resources")
        if sim is not None
        else None
    )
    cr_direct = cr_h is not None and (
        period in set(cr_h.get_input_periods(branch_name=bn))
    )
    if cr_direct:
        cr_mk_h = (
            person.get_holder("medicaid_ltss_countable_resources_explicit_marker")
            if "medicaid_ltss_countable_resources_explicit_marker"
            in sim.tax_benefit_system.variables
            else None
        )
        if cr_mk_h is not None and (
            period in set(cr_mk_h.get_input_periods(branch_name=bn))
        ):
            cr_row_exp = np.asarray(
                person("medicaid_ltss_countable_resources_explicit_marker", period),
                dtype=bool,
            )
        else:
            cr_row_exp = np.ones_like(ind_r, dtype=bool)
    else:
        cr_row_exp = np.zeros_like(ind_r, dtype=bool)
    return np.where(ind_row_exp, ind_r, np.where(cr_row_exp, dir_r, ind_r))


def _b14_direct_or_reformed_ci64(person, period, sim, bn):
    """Return ``(has_direct_or_reformed, eff_ci64)`` for CT/IL/ME countable income."""

    def _with_r(v_a, r_a):
        v32 = np.asarray(v_a, dtype=np.float32)
        r32 = np.asarray(r_a, dtype=np.float32)
        return np.where(
            r32 != 0.0,
            np.maximum(v32.astype(np.float64) + r32.astype(np.float64), 0.0),
            _b14_recover_cents(np.maximum(v32, 0.0)),
        )

    ci_ov = _b14_recover_cents(
        person("medicaid_ltss_countable_income_override", period)
    )
    ci_dir_mk = np.asarray(
        person("medicaid_ltss_countable_income_explicit_marker", period), dtype=bool
    )
    ci_reformed = sim is not None and _is_reformed_in_tbs(
        getattr(sim, "tax_benefit_system", None),
        "medicaid_ltss_countable_income",
        period,
    )
    ci_val = _with_r(
        person("medicaid_ltss_countable_income", period),
        person("medicaid_ltss_countable_income_precision_residual", period),
    )
    has_direct = (ci_ov >= 0.0) | ci_dir_mk | ci_reformed
    eff_ci = np.where(ci_ov >= 0.0, np.maximum(ci_ov, 0.0), ci_val)
    return has_direct, eff_ci


def _b14_with_res64_helper(val_arr, res_arr):
    v32 = np.asarray(val_arr, dtype=np.float32)
    r32 = np.asarray(res_arr, dtype=np.float32)
    return np.where(
        r32 != 0.0,
        np.maximum(v32.astype(np.float64) + r32.astype(np.float64), 0.0),
        _b14_recover_cents(np.maximum(v32, 0.0)),
    )


def compute_il_spenddown_excess64(person, period, parameters):
    """Compute Illinois MANG(AABD) 1-month income spenddown excess in float64."""
    res = compute_il_same_room_budgets64(person, period, parameters)
    use_cpl = res["il_is_couple"] & ~res["il_choose_ind"]
    return np.where(use_cpl, res["il_cpl_ex64"], res["il_ind_ex64"]), use_cpl


def compute_il_same_room_budgets64(person, period, parameters):
    """Compute coherent Illinois individual and same-room couple LTSS budgets.

    Per 89 Ill. Adm. Code §§ 120.61, 120.330(c), 120.360(e), 120.362,
    120.370(a), 120.382, 120.384(c), IDHS PM 15-04-04, and 42 C.F.R.
    § 435.602(a)(2)(iv):
    - Drops cents per payment stream (honoring explicit monthly SSDI zeros).
    - Recognizes ``is_ssi_disabled`` for IRWE and deducts
      ``il_medicaid_ltss_recognized_employment_expenses`` (§ 120.370(a)).
    - Does NOT re-subtract the $25 AABD exemption when countable income is
      supplied directly or reformed via ``medicaid_ltss_countable_income``.
    - Allows same-room institutional spouses to select ONE coherent living
      arrangement (individual vs couple) across BOTH income and resources,
      preferring individual budgeting when it coherently passes both screens.
    """
    p_il = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial.il
    year = period.this_year
    sim = getattr(person, "simulation", None)
    bn = getattr(sim, "branch_name", "default") if sim is not None else "default"
    tbs_vars = sim.tax_benefit_system.variables if sim is not None else {}

    def _sum_truncated_leaves(var_name, depth=0):
        if depth > 6 or var_name not in tbs_vars:
            return np.zeros(person.count, dtype=np.float64)
        var_obj = tbs_vars[var_name]
        adds = getattr(var_obj, "adds", None)
        subs = getattr(var_obj, "subtracts", None)
        if (
            adds
            and isinstance(adds, (list, tuple))
            and not subs
            and var_obj.get_formula(year) is None
        ):
            vh = person.get_holder(var_name) if sim is not None else None
            if vh is None or year not in vh.get_input_periods(branch_name=bn):
                tot = np.zeros(person.count, dtype=np.float64)
                for child in adds:
                    tot = tot + _sum_truncated_leaves(child, depth + 1)
                return tot
        val_yr = _b14_recover_cents(person(var_name, year))
        if var_name == "social_security_disability" and sim is not None:
            noncal_cov, noncal_mo = resolve_b14_ssdi_monthly_override(
                person, period, year, sim, bn
            )
            if np.any(noncal_cov):
                val_yr = np.where(noncal_cov, noncal_mo * 12.0, val_yr)
        return np.floor(np.maximum(val_yr, 0.0) / 12.0 + 1e-9)

    u_ov = _b14_recover_cents(
        person("medicaid_ltss_gross_unearned_income_override", period)
    )
    u_rep = _b14_recover_cents(
        person("medicaid_ltss_reported_gross_unearned_income", period)
    )
    u_direct = np.where(u_ov >= 0.0, u_ov, u_rep)
    u_use_annual = (u_ov < 0.0) & (u_rep == -1)

    u_sources = parameters(year).gov.ssa.ssi.income.sources.unearned
    u_ann_trunc = np.zeros(person.count, dtype=np.float64)
    if np.any(u_use_annual):
        uh = person.get_holder("ssi_unearned_income") if sim is not None else None
        u_overridden = uh is not None and year in uh.get_input_periods(branch_name=bn)
        if u_overridden or not all(s in tbs_vars for s in u_sources):
            u_ann_trunc = np.floor(
                np.maximum(
                    _b14_recover_cents(
                        person("medicaid_ltss_gross_unearned_income", period)
                    ),
                    0.0,
                )
                + 1e-9
            )
        else:
            for src in u_sources:
                u_ann_trunc = u_ann_trunc + _sum_truncated_leaves(src)
    il_u64 = np.where(
        u_use_annual,
        u_ann_trunc,
        np.floor(np.maximum(u_direct, 0.0) + 1e-9),
    )

    e_ov = _b14_recover_cents(
        person("medicaid_ltss_gross_earned_income_override", period)
    )
    e_rep = _b14_recover_cents(
        person("medicaid_ltss_reported_gross_earned_income", period)
    )
    e_direct = np.where(e_ov >= 0.0, e_ov, e_rep)
    e_use_annual = (e_ov < 0.0) & (e_rep == -1)
    e_sources = parameters(year).gov.ssa.ssi.income.sources.earned
    e_ann_trunc = np.zeros(person.count, dtype=np.float64)
    if np.any(e_use_annual):
        eh = person.get_holder("ssi_earned_income") if sim is not None else None
        e_overridden = eh is not None and year in eh.get_input_periods(branch_name=bn)
        if e_overridden or not all(s in tbs_vars for s in e_sources):
            e_ann_trunc = np.floor(
                np.maximum(
                    _b14_recover_cents(
                        person("medicaid_ltss_gross_earned_income", period)
                    ),
                    0.0,
                )
                + 1e-9
            )
        else:
            for src in e_sources:
                e_ann_trunc = e_ann_trunc + _sum_truncated_leaves(src)
    il_e64 = np.where(
        e_use_annual,
        e_ann_trunc,
        np.floor(np.maximum(e_direct, 0.0) + 1e-9),
    )

    # Respect explicit or reformed countable-income totals directly WITHOUT
    # re-subtracting Illinois's $25 exemption (IDHS PM 15-04-04 Step 1).
    il_has_ci_direct, il_ci_direct64 = _b14_direct_or_reformed_ci64(
        person, period, sim, bn
    )

    il_is_blind = np.asarray(person("is_blind", year), dtype=bool)
    il_e_ex_ad = np.minimum(il_e64, 20.0) + 0.5 * np.minimum(
        np.maximum(il_e64 - 20.0, 0.0), 60.0
    )
    il_e_ex_bl = np.minimum(il_e64, 85.0) + 0.5 * np.maximum(il_e64 - 85.0, 0.0)
    # 89 Ill. Adm. Code § 120.370(a) & IDHS PM 15-04-04 Step 1: deduct
    # recognized employment expenses (il_medicaid_ltss_recognized_employment_expenses)
    # and disability/blindness work expenses (IRWE / BWE, recognizing is_ssi_disabled).
    il_ssdi_ended = np.asarray(
        person("medicaid_ltss_ssdi_entitlement_ended", period), dtype=bool
    )
    il_ssdi_cur = _b14_recover_cents(
        np.maximum(person("social_security_disability", year), 0.0)
    )
    _il_nc_cov, _il_nc_val = resolve_b14_ssdi_monthly_override(
        person, period, year, sim, bn
    )
    if np.any(_il_nc_cov):
        il_ssdi_cur = np.where(_il_nc_cov, _il_nc_val, il_ssdi_cur)
    il_disabled = (
        np.asarray(person("is_disabled", year), dtype=bool)
        | np.asarray(person("is_ssi_disabled", year), dtype=bool)
        | np.asarray(person("meets_ssi_disability_criteria", year), dtype=bool)
        | ((~il_ssdi_ended) & (il_ssdi_cur > 0.0))
    )
    il_raw_irwe64 = _b14_recover_cents(
        np.maximum(
            person("medicaid_ltss_impairment_related_work_expenses", period), 0.0
        )
    )
    il_excl_irwe64 = _b14_recover_cents(
        np.maximum(
            person("medicaid_ltss_excluded_impairment_related_work_expenses", period),
            0.0,
        )
    )
    il_irwe64 = np.where(
        il_disabled & ~il_is_blind,
        np.minimum(np.maximum(il_raw_irwe64, il_excl_irwe64), il_e64),
        il_excl_irwe64,
    )
    il_bwe64 = _b14_recover_cents(
        np.maximum(person("medicaid_ltss_blind_work_expenses", period), 0.0)
    )
    il_recog_emp64 = _b14_recover_cents(
        np.maximum(
            person("il_medicaid_ltss_recognized_employment_expenses", period), 0.0
        )
    )
    il_net_e64 = np.maximum(
        il_e64
        - np.where(il_is_blind, il_e_ex_bl, il_e_ex_ad)
        - il_recog_emp64
        - il_irwe64
        - il_bwe64,
        0.0,
    )

    au_size = person("medicaid_ltss_assistance_unit_size", period)
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    has_cs = np.asarray(
        person("medicaid_ltss_has_community_spouse", period), dtype=bool
    )
    il_is_couple = (
        (au_size == 2)
        & (person.marital_unit.nb_persons() == 2)
        & (person.marital_unit.sum(setting == settings.INSTITUTIONAL) == 2)
        & (~has_cs)
    )

    il_raw_ind_cnt64 = np.maximum(il_u64 + il_net_e64 - 25.0, 0.0)
    il_ind_cnt64 = np.where(
        il_has_ci_direct,
        np.floor(np.maximum(il_ci_direct64, 0.0) + 1e-9),
        il_raw_ind_cnt64,
    )
    il_ind_ex64 = np.maximum(
        il_ind_cnt64 - float(p_il.medically_needy.income_level), 0.0
    )
    il_cpl_gross_part = np.where(il_has_ci_direct, 0.0, il_u64 + il_net_e64)
    il_cpl_dir_part = np.where(
        il_has_ci_direct, np.floor(np.maximum(il_ci_direct64, 0.0) + 1e-9), 0.0
    )
    il_cpl_any_gross = person.marital_unit.any(~il_has_ci_direct)
    il_cpl_cnt64 = np.maximum(
        person.marital_unit.sum(il_cpl_gross_part)
        - np.where(il_cpl_any_gross, 25.0, 0.0),
        0.0,
    ) + person.marital_unit.sum(il_cpl_dir_part)
    il_cpl_ex64 = np.maximum(
        il_cpl_cnt64 - float(p_il.medically_needy.income_level_couple), 0.0
    )

    # Coherent individual vs couple selection for same-room IL spouses
    # (42 C.F.R. § 435.602(a)(2)(iv) & IDHS PM 15-04-04).
    is_hosp = np.asarray(
        person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
    )
    coc_exp = np.asarray(
        person("medicaid_ltss_cost_of_care_explicit_marker", period), dtype=bool
    )
    coc64 = np.where(
        coc_exp,
        _b14_with_res64_helper(
            person("medicaid_ltss_cost_of_care", period),
            person("medicaid_ltss_cost_of_care_precision_residual", period),
        ),
        0.0,
    )
    proj64 = np.where(is_hosp, 0.0, coc64)
    inc_fac64 = _b14_with_res64_helper(
        person("medicaid_ltss_incurred_facility_care_expenses", period),
        person(
            "medicaid_ltss_incurred_facility_care_expenses_precision_residual", period
        ),
    )
    fac64 = np.where(inc_fac64 > 0.0, inc_fac64, proj64)
    mn_exp64 = _b14_with_res64_helper(
        person("medicaid_ltss_medically_needy_expenses", period),
        person("medicaid_ltss_medically_needy_expenses_precision_residual", period),
    )
    ind_off64 = fac64 + mn_exp64
    cpl_off64 = person.marital_unit.sum(fac64) + person.marital_unit.sum(mn_exp64)
    il_ind_inc_ok = np.round(il_ind_ex64, 6) <= np.round(ind_off64, 6)
    il_ind_rem64 = np.maximum(ind_off64 - il_ind_ex64, 0.0)
    ind_res64 = _b14_ind_res_row64(person, period, sim, bn)
    il_ind_res_lim = float(p_il.resources.individual)
    il_ind_res_ok = np.round(
        np.maximum(ind_res64 - il_ind_res_lim, 0.0), 6
    ) <= np.round(il_ind_rem64, 6)
    il_choose_ind = il_is_couple & il_ind_inc_ok & il_ind_res_ok
    return {
        "il_is_couple": il_is_couple,
        "il_choose_ind": il_choose_ind,
        "il_ind_ex64": il_ind_ex64,
        "il_cpl_ex64": il_cpl_ex64,
        "il_ind_off64": ind_off64,
        "il_cpl_off64": cpl_off64,
        "il_ind_res64": ind_res64,
    }


def compute_ct_same_room_budgets64(person, period, parameters):
    """Compute coherent Connecticut individual and same-room couple LTSS budgets.

    Per Approved SPA CT-20-0003 pp. 12, 23-24, 37, UPM §§ 5030.10, 5030.15,
    5045.10, and 5520.20(B):
    - Anchors the 6-month prospective budget period to the continuous
      institutional spell start (mod 6) so subsequent months inside the same
      6-month block retain bills incurred earlier in that block.
    - Loops month-by-month across the 6-month block for mid-period MNIL updates
      ($835/$1,128 Jan-Feb -> $851/$1,153 Mar+), per-month Medicaid-rate
      projected care (respecting explicit $0 months), incurred facility care
      (medicaid_ltss_incurred_facility_care_expenses), and non-facility bills.
    - Applies the $562 unearned disregard per member before summing couple net
      unearned income, deducts qualifying IRWE before halving earned income,
      honors explicit/reformed medicaid_ltss_countable_income and explicit
      monthly SSDI zeros, and selects ONE coherent living-arrangement budget.
    """
    p_cur = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
    fbr_cur = parameters(period).gov.ssa.ssi.amount
    state = person.household("state_code", period)
    states = state.possible_values
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    au_size = person("medicaid_ltss_assistance_unit_size", period)
    has_cs = np.asarray(
        person("medicaid_ltss_has_community_spouse", period), dtype=bool
    )
    ct_is_couple = (
        (state == states.CT)
        & (au_size == 2)
        & (person.marital_unit.nb_persons() == 2)
        & (person.marital_unit.sum(setting == settings.INSTITUTIONAL) == 2)
        & (~has_cs)
    )
    ct_sim = getattr(person, "simulation", None)
    ct_bn = (
        getattr(ct_sim, "branch_name", "default") if ct_sim is not None else "default"
    )

    def _b14_with_res64(val_arr, res_arr):
        return _b14_with_res64_helper(val_arr, res_arr)

    def _ct_month_income_irwe64(p_m):
        u_res_m = person(
            "medicaid_ltss_reported_gross_unearned_income_precision_residual", p_m
        )
        e_res_m = person(
            "medicaid_ltss_reported_gross_earned_income_precision_residual", p_m
        )
        ci_raw_m = person("medicaid_ltss_individual_countable_income", p_m)
        e_raw_m = person("medicaid_ltss_qit_adjusted_earned_income", p_m)
        e_m_val = _b14_with_res64(e_raw_m, e_res_m)
        u_raw_diff_m = np.maximum(
            np.asarray(ci_raw_m, dtype=np.float32)
            - np.asarray(e_raw_m, dtype=np.float32),
            0.0,
        )
        u_m_val = _b14_with_res64(u_raw_diff_m, u_res_m)
        # Respect explicit or reformed medicaid_ltss_countable_income as the
        # authoritative total (without retaining raw earnings above it).
        has_ci_direct_m, eff_ci_m = _b14_direct_or_reformed_ci64(
            person, p_m, ct_sim, ct_bn
        )
        if np.any(has_ci_direct_m):
            u_m_val = np.where(has_ci_direct_m, eff_ci_m, u_m_val)
            e_m_val = np.where(has_ci_direct_m, 0.0, e_m_val)
        irwe_m_val = _b14_recover_cents(
            np.maximum(
                person("medicaid_ltss_excluded_impairment_related_work_expenses", p_m),
                0.0,
            )
        )
        return u_m_val, e_m_val, irwe_m_val

    u_cur, e_cur, irwe_cur = _ct_month_income_irwe64(period)
    ci_cur = u_cur + e_cur
    ct_is_blind = np.asarray(person("is_blind", period.this_year), dtype=bool)
    ct_e_base = np.where(ct_is_blind, 85.0, 65.0)
    ct_months_int = int(round(float(p_cur.ct.medically_needy.spenddown_months)))

    # Anchor CT's 6-month prospective budget period to the continuous
    # institutional spell start (mod 6) so evaluating month 2..6 retains
    # bills incurred earlier in the same 6-month block.
    ct_start_off = np.zeros(person.count, dtype=np.int64)
    ct_active = (state == states.CT) & (setting == settings.INSTITUTIONAL)
    if np.any(ct_active):
        spell_len = np.zeros(person.count, dtype=np.int64)
        still_ct = ct_active.copy()
        for k_step in range(1, 61):
            if not np.any(still_ct):
                break
            p_chk = period.offset(-k_step, "month")
            s_chk = person("medicaid_ltss_setting", p_chk)
            in_s = still_ct & (s_chk == settings.INSTITUTIONAL)
            spell_len = np.where(in_s, k_step, spell_len)
            still_ct = in_s
        ct_start_off = np.where(ct_active, spell_len % ct_months_int, 0)

    ct_inc_vars = (
        "medicaid_ltss_reported_gross_unearned_income",
        "medicaid_ltss_gross_unearned_income_override",
        "medicaid_ltss_reported_gross_earned_income",
        "medicaid_ltss_gross_earned_income_override",
        "medicaid_ltss_countable_income",
        "medicaid_ltss_countable_income_override",
        "medicaid_ltss_individual_countable_income_override",
        "medicaid_ltss_impairment_related_work_expenses",
    )
    ct_inc_input_ps = {}
    coc_in_ps_ct = set()
    if ct_sim is not None:
        for vn in ct_inc_vars:
            vh = person.get_holder(vn)
            if vh is not None:
                ct_inc_input_ps[vn] = set(vh.get_input_periods(branch_name=ct_bn))
        coc_h_ct = person.get_holder("medicaid_ltss_cost_of_care")
        if coc_h_ct is not None:
            coc_in_ps_ct = set(coc_h_ct.get_input_periods(branch_name=ct_bn))

    def _ct_has_explicit_m(p_m):
        if ct_sim is None:
            return np.zeros(person.count, dtype=bool)
        mask = np.zeros(person.count, dtype=bool)
        for vn, ps_set in ct_inc_input_ps.items():
            if p_m in ps_set:
                arr_v = person.get_holder(vn).get_array(p_m, branch_name=ct_bn)
                if arr_v is not None:
                    a = np.asarray(arr_v, dtype=np.float64)
                    if vn.endswith("_override") or "reported_gross_" in vn:
                        mask |= a >= 0.0
                    elif vn == "medicaid_ltss_countable_income":
                        mask |= np.asarray(
                            person(
                                "medicaid_ltss_countable_income_explicit_marker", p_m
                            ),
                            dtype=bool,
                        )
                    else:
                        mask |= a > 0.0
        ssdi_cov_m, _ = resolve_b14_ssdi_monthly_override(
            person, p_m, p_m.this_year, ct_sim, ct_bn
        )
        mask |= ssdi_cov_m
        return mask

    # Evaluate each anchored 6-month block (income, MNIL, per-month Medicaid
    # rate projection, incurred facility care, and non-facility bills).
    ind_6mo_ex64 = np.zeros(person.count, dtype=np.float64)
    cpl_6mo_ex64 = np.zeros(person.count, dtype=np.float64)
    ind_6mo_off64 = np.zeros(person.count, dtype=np.float64)
    cpl_6mo_off64 = np.zeros(person.count, dtype=np.float64)
    unique_ct_offs = (
        {int(ct_start_off[i]) for i in np.flatnonzero(ct_active)}
        if np.any(ct_active)
        else {0}
    )
    for off_v in unique_ct_offs:
        row_m = (
            ct_active & (ct_start_off == off_v)
            if np.any(ct_active)
            else np.ones(person.count, dtype=bool)
        )
        b_start = period.offset(-off_v, "month") if off_v > 0 else period
        u_0, e_0, irwe_0 = _ct_month_income_irwe64(b_start)
        coc_exp_0 = np.asarray(
            person("medicaid_ltss_cost_of_care_explicit_marker", b_start), dtype=bool
        )
        coc_0 = np.where(
            coc_exp_0,
            _b14_with_res64(
                person("medicaid_ltss_cost_of_care", b_start),
                person("medicaid_ltss_cost_of_care_precision_residual", b_start),
            ),
            0.0,
        )
        b_ind_app = np.zeros(person.count, dtype=np.float64)
        b_ind_mnil = 0.0
        b_cpl_app = np.zeros(person.count, dtype=np.float64)
        b_cpl_mnil = 0.0
        b_ind_fac = np.zeros(person.count, dtype=np.float64)
        b_ind_exp = np.zeros(person.count, dtype=np.float64)
        for m_off in range(ct_months_int):
            p_m = b_start.offset(m_off, "month") if m_off > 0 else b_start
            p_m_ct = parameters(
                p_m
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.ct.medically_needy
            u_dis_m = float(p_m_ct.unearned_income_disregard)
            mnil_ind_m = float(p_m_ct.income_level)
            mnil_cpl_m = float(p_m_ct.income_level_couple)
            if m_off == 0:
                u_m, e_m, irwe_m = u_0, e_0, irwe_0
            else:
                has_exp_m = _ct_has_explicit_m(p_m)
                if np.any(has_exp_m) or p_m.this_year != b_start.this_year:
                    u_m_raw, e_m_raw, irwe_m_raw = _ct_month_income_irwe64(p_m)
                    use_m = has_exp_m | (p_m.this_year != b_start.this_year)
                    u_m = np.where(use_m, u_m_raw, u_0)
                    e_m = np.where(use_m, e_m_raw, e_0)
                    irwe_m = np.where(use_m, irwe_m_raw, irwe_0)
                else:
                    u_m, e_m, irwe_m = u_0, e_0, irwe_0
            net_u_m = np.maximum(u_m - u_dis_m, 0.0)
            net_e_m = 0.5 * np.maximum(e_m - ct_e_base - irwe_m, 0.0)
            b_ind_app = b_ind_app + (net_u_m + net_e_m)
            b_ind_mnil += mnil_ind_m
            b_cpl_app = b_cpl_app + (
                person.marital_unit.sum(net_u_m) + person.marital_unit.sum(net_e_m)
            )
            b_cpl_mnil += mnil_cpl_m

            is_h_m = np.asarray(
                person("medicaid_ltss_is_hospital_inpatient", p_m), dtype=bool
            )
            inc_fac_m = _b14_with_res64(
                person("medicaid_ltss_incurred_facility_care_expenses", p_m),
                person(
                    "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                    p_m,
                ),
            )
            if m_off == 0:
                proj_m = np.where(is_h_m, 0.0, coc_0)
            elif p_m in coc_in_ps_ct:
                coc_exp_m = np.asarray(
                    person("medicaid_ltss_cost_of_care_explicit_marker", p_m),
                    dtype=bool,
                )
                coc_m_val = _b14_with_res64(
                    person("medicaid_ltss_cost_of_care", p_m),
                    person("medicaid_ltss_cost_of_care_precision_residual", p_m),
                )
                proj_m = np.where(is_h_m, 0.0, np.where(coc_exp_m, coc_m_val, coc_0))
            else:
                proj_m = np.where(is_h_m, 0.0, coc_0)
            b_ind_fac = b_ind_fac + np.where(inc_fac_m > 0.0, inc_fac_m, proj_m)
            if p_m.start <= period.start:
                b_ind_exp = b_ind_exp + _b14_with_res64(
                    person("medicaid_ltss_medically_needy_expenses", p_m),
                    person(
                        "medicaid_ltss_medically_needy_expenses_precision_residual", p_m
                    ),
                )
        ind_6mo_ex64 = np.where(
            row_m, np.maximum(b_ind_app - b_ind_mnil, 0.0), ind_6mo_ex64
        )
        cpl_6mo_ex64 = np.where(
            row_m, np.maximum(b_cpl_app - b_cpl_mnil, 0.0), cpl_6mo_ex64
        )
        ind_6mo_off64 = np.where(row_m, b_ind_fac + b_ind_exp, ind_6mo_off64)
        cpl_6mo_off64 = np.where(
            row_m,
            person.marital_unit.sum(b_ind_fac) + person.marital_unit.sum(b_ind_exp),
            cpl_6mo_off64,
        )

    ct_ind_mn_ok = np.round(ind_6mo_ex64, 6) <= np.round(ind_6mo_off64, 6)
    ct_cpl_mn_ok = np.round(cpl_6mo_ex64, 6) <= np.round(cpl_6mo_off64, 6)

    # DSS P-5520.15 & 42 CFR § 435.236 / CMS MACPro IG p. 3: CT compares the
    # assistance unit's gross income against the single institutional cap
    # ($2,982 in 2026), never a doubled $5,964 cap.
    ind_special_lim = float(p_cur.ct.special_income_limit.rate * fbr_cur.individual)
    cpl_special_lim = ind_special_lim
    ct_ind_special = np.round(ci_cur, 9) < np.round(ind_special_lim, 9)
    ct_cpl_special = np.round(person.marital_unit.sum(ci_cur), 9) < np.round(
        cpl_special_lim, 9
    )
    ct_ind_inc_ok = ct_ind_special | ct_ind_mn_ok
    ct_cpl_inc_ok = ct_cpl_special | ct_cpl_mn_ok

    ind_res64 = _b14_ind_res_row64(person, period, ct_sim, ct_bn)
    ct_ind_res_ok = np.round(ind_res64, 6) <= np.round(
        float(p_cur.ct.resources.individual), 6
    )
    ct_cpl_res_ok = np.round(person.marital_unit.sum(ind_res64), 6) <= np.round(
        float(p_cur.ct.resources.couple), 6
    )
    ct_ind_both = ct_ind_inc_ok & ct_ind_res_ok
    ct_choose_ind = ct_is_couple & ct_ind_both
    return {
        "ct_is_couple": ct_is_couple,
        "ct_choose_ind": ct_choose_ind,
        "ct_ind_special": ct_ind_special,
        "ct_cpl_special": ct_cpl_special,
        "ct_ind_mn_ok": ct_ind_mn_ok,
        "ct_cpl_mn_ok": ct_cpl_mn_ok,
        "ct_ind_res_ok": ct_ind_res_ok,
        "ct_cpl_res_ok": ct_cpl_res_ok,
    }


def compute_me_same_room_budgets64(person, period, parameters):
    """Compute coherent Maine individual and same-room couple LTSS budgets.

    Per Approved SPA ME-20-0005 pp. 11, 19-21, 10-144 C.M.R. ch. 332 Parts 7,
    10, 14, 16, 17, 20 C.F.R. § 416.1124(c)(12), and 42 C.F.R. § 435.831:
    - Applies Part 17 exclusions and single-month state/local GA ONCE in exact
      float64 (keeping earned & unearned separate so mixed streams never pick
      up float32 sum rounding error) and honors explicit/reformed countable
      income totals.
    - Excludes countable medicaid_ltss_needs_based_income from the federal $20
      general disregard (20 C.F.R. § 416.1124(c)(12)).
    - Anchors BOTH nursing-facility and acute-hospital 6-month deductible
      blocks to me_medicaid_ltss_deductible_budget_start_offset (or spell-start
      mod 6), accumulating bills across the block and carrying over unused or
      remaining unpaid prior-block medical expenses above the prior block's OWN
      deductible (ME-20-0005 p. 21 § C.2.c).
    - Selects ONE coherent living arrangement (individual vs couple) across
      pathway, income, and resource tests for same-room institutional spouses.
    """
    p_cur = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
    fbr_cur = parameters(period).gov.ssa.ssi.amount
    state = person.household("state_code", period)
    states = state.possible_values
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    au_size = person("medicaid_ltss_assistance_unit_size", period)
    has_cs = np.asarray(
        person("medicaid_ltss_has_community_spouse", period), dtype=bool
    )
    me_is_couple = (
        (state == states.ME)
        & (au_size == 2)
        & (person.marital_unit.nb_persons() == 2)
        & (person.marital_unit.sum(setting == settings.INSTITUTIONAL) == 2)
        & (~has_cs)
    )
    is_hosp = np.asarray(
        person("medicaid_ltss_is_hospital_inpatient", period), dtype=bool
    )

    def _b14_with_res64(val_arr, res_arr):
        return _b14_with_res64_helper(val_arr, res_arr)

    sim_me = getattr(person, "simulation", None)
    bn_me = (
        getattr(sim_me, "branch_name", "default") if sim_me is not None else "default"
    )
    me_priv64 = _b14_with_res64(
        person("me_medicaid_ltss_private_pay_facility_rate", period),
        person("me_medicaid_ltss_private_pay_facility_rate_precision_residual", period),
    )

    def _me_month_income_parts64(p_m):
        # Keep earned and unearned streams separate in float64 (avoiding
        # float32 subtraction from combined ci_raw) and honor explicit/reformed
        # medicaid_ltss_countable_income.
        e_raw_m = person("medicaid_ltss_qit_adjusted_earned_income", p_m)
        u_raw_m = person("medicaid_ltss_qit_adjusted_unearned_income", p_m)
        e_res_m = person(
            "medicaid_ltss_reported_gross_earned_income_precision_residual", p_m
        )
        u_res_m = person(
            "medicaid_ltss_reported_gross_unearned_income_precision_residual", p_m
        )
        me_e_m = _b14_with_res64(e_raw_m, e_res_m)
        # Reconstruct unearned after VA A&A / federal non-income exclusions in float64.
        va_aa_m = _b14_recover_cents(
            np.maximum(person("medicaid_ltss_va_aid_and_attendance_income", p_m), 0.0)
        )
        non_inc_m = _b14_recover_cents(
            np.maximum(person("medicaid_ltss_excluded_non_income", p_m), 0.0)
        )
        u_gross_m = _b14_with_res64(u_raw_m, u_res_m)
        u_after_fed_m = np.maximum(u_gross_m - va_aa_m - non_inc_m, 0.0)
        ci_raw_m = person("medicaid_ltss_individual_countable_income", p_m)
        ci_diff_m = np.maximum(
            np.asarray(ci_raw_m, dtype=np.float32)
            - np.asarray(e_raw_m, dtype=np.float32),
            0.0,
        )
        # Use exact float64 u_after_fed_m whenever consistent with ci_raw_m
        # (within float32 tolerance); otherwise fall back to ci_diff_m.
        tol_m = np.maximum(
            2.0
            * np.spacing(np.abs(np.asarray(ci_raw_m, dtype=np.float32))).astype(
                np.float64
            ),
            1e-4,
        )
        me_u_m = np.where(
            np.abs(u_after_fed_m - ci_diff_m.astype(np.float64)) <= tol_m,
            u_after_fed_m,
            _b14_with_res64(ci_diff_m, u_res_m),
        )
        has_ci_dir_m, eff_ci_m = _b14_direct_or_reformed_ci64(
            person, p_m, sim_me, bn_me
        )
        if np.any(has_ci_dir_m):
            me_u_m = np.where(has_ci_dir_m, eff_ci_m, me_u_m)
            me_e_m = np.where(has_ci_dir_m, 0.0, me_e_m)
        me_extra_m = _b14_recover_cents(
            np.maximum(person("me_medicaid_ltss_excluded_income", p_m), 0.0)
        )
        sl_exp_m = np.asarray(
            person(
                "medicaid_ltss_state_local_needs_based_assistance_explicit_marker", p_m
            ),
            dtype=bool,
        )
        sl_v_m = (
            sim_me.tax_benefit_system.variables.get(
                "medicaid_ltss_state_local_needs_based_assistance"
            )
            if sim_me is not None
            else None
        )
        sl_calc_m = sl_v_m is not None and (
            bool(getattr(sl_v_m, "adds", None))
            or bool(getattr(sl_v_m, "subtracts", None))
            or sl_v_m.get_formula(p_m) is not None
        )
        sl_val_m = _b14_with_res64(
            person("medicaid_ltss_state_local_needs_based_assistance", p_m),
            person(
                "medicaid_ltss_state_local_needs_based_assistance_precision_residual",
                p_m,
            ),
        )
        me_sl_m = np.where(~sl_exp_m & (not sl_calc_m), 0.0, sl_val_m)
        tot_excl_m = me_extra_m + me_sl_m
        u_post_m = np.maximum(me_u_m - tot_excl_m, 0.0)
        excl_rem_m = np.maximum(tot_excl_m - me_u_m, 0.0)
        e_post_m = np.maximum(me_e_m - excl_rem_m, 0.0)
        # 20 C.F.R. § 416.1124(c)(12) & Maine Rule Part 7 § 2.1.1: federal $20
        # general exclusion does NOT apply to countable needs-based income.
        nb_u_m = np.minimum(
            _b14_recover_cents(
                np.maximum(person("medicaid_ltss_needs_based_income", p_m), 0.0)
            ),
            u_post_m,
        )
        irwe_m = _b14_recover_cents(
            np.maximum(
                person("medicaid_ltss_excluded_impairment_related_work_expenses", p_m),
                0.0,
            )
        )
        bwe_m = _b14_recover_cents(
            np.maximum(person("medicaid_ltss_blind_work_expenses", p_m), 0.0)
        )
        return u_post_m, e_post_m, nb_u_m, irwe_m, bwe_m

    def _me_abd_ci_from_parts(u_post_m, e_post_m, nb_u_m, irwe_m, bwe_m):
        non_nb_u = np.maximum(u_post_m - nb_u_m, 0.0)
        gen_u = np.minimum(non_nb_u, 20.0)
        gen_rem = np.maximum(20.0 - gen_u, 0.0)
        net_u_ind = np.maximum(u_post_m - gen_u, 0.0)
        net_e_ind = np.maximum(
            0.5 * np.maximum(e_post_m - gen_rem - 65.0 - irwe_m, 0.0) - bwe_m,
            0.0,
        )
        ind_ci = net_u_ind + net_e_ind

        cpl_u = person.marital_unit.sum(u_post_m)
        cpl_nb_u = person.marital_unit.sum(nb_u_m)
        cpl_e = person.marital_unit.sum(e_post_m)
        cpl_irwe = person.marital_unit.sum(irwe_m)
        cpl_bwe = person.marital_unit.sum(bwe_m)
        cpl_non_nb_u = np.maximum(cpl_u - cpl_nb_u, 0.0)
        cpl_gen_u = np.minimum(cpl_non_nb_u, 20.0)
        cpl_gen_rem = np.maximum(20.0 - cpl_gen_u, 0.0)
        cpl_net_u = np.maximum(cpl_u - cpl_gen_u, 0.0)
        cpl_net_e = np.maximum(
            0.5 * np.maximum(cpl_e - cpl_gen_rem - 65.0 - cpl_irwe, 0.0) - cpl_bwe,
            0.0,
        )
        cpl_ci = cpl_net_u + cpl_net_e
        return ind_ci, cpl_ci

    me_u_post64, me_e_post64, me_nb_u64, me_irwe64, me_bwe64 = _me_month_income_parts64(
        period
    )
    me_gross64 = me_u_post64 + me_e_post64
    me_cpl_gross64 = person.marital_unit.sum(me_gross64)

    me_under_priv_cap = is_hosp | (
        (me_priv64 > 0.0) & (np.round(me_gross64, 6) < np.round(me_priv64, 6))
    )
    me_cpl_priv_ok = person.marital_unit.all(me_under_priv_cap)
    me_sil = float(p_cur.me.special_income_limit.rate * fbr_cur.individual)
    me_ind_special_ok = me_under_priv_cap & np.where(
        is_hosp,
        np.round(me_gross64, 9) <= np.round(me_sil, 9),
        np.round(me_gross64, 9) < np.round(me_sil, 9),
    )
    me_cpl_special_ok = me_cpl_priv_ok & np.where(
        is_hosp,
        np.round(me_cpl_gross64, 9) <= np.round(me_sil, 9),
        np.round(me_cpl_gross64, 9) < np.round(me_sil, 9),
    )

    me_abd_ind_ci64, me_abd_cpl_ci64 = _me_abd_ci_from_parts(
        me_u_post64, me_e_post64, me_nb_u64, me_irwe64, me_bwe64
    )

    me_pil_ind = float(p_cur.me.medically_needy.income_level)
    me_pil_cpl = float(p_cur.me.medically_needy.income_level_couple)
    me_st_dis_ind = float(p_cur.me.medically_needy.state_disregard_individual)
    me_st_dis_cpl = float(p_cur.me.medically_needy.state_disregard_couple)
    me_months_int = int(round(float(p_cur.me.medically_needy.deductible_months)))
    me_months = float(me_months_int)

    # Anchor fixed 6-month deductible blocks for BOTH nursing-facility and
    # acute-hospital MaineCare stays (ME-20-0005 pp. 19-21, Maine Rule § 14-5.2.2).
    me_active = (state == states.ME) & (setting == settings.INSTITUTIONAL)
    eff_off = np.zeros(person.count, dtype=np.int64)
    if np.any(me_active):
        raw_off = np.asarray(
            person("me_medicaid_ltss_deductible_budget_start_offset", period),
            dtype=np.int64,
        )
        eff_off = np.where(raw_off >= 0, np.clip(raw_off, 0, me_months_int - 1), -1)
        need_auto = me_active & (eff_off < 0)
        if np.any(need_auto):
            spell_len = np.zeros(person.count, dtype=np.int64)
            still_auto = need_auto.copy()
            for k_step in range(1, 61):
                if not np.any(still_auto):
                    break
                p_chk = period.offset(-k_step, "month")
                s_chk = person("medicaid_ltss_setting", p_chk)
                in_s = still_auto & (s_chk == settings.INSTITUTIONAL)
                spell_len = np.where(in_s, k_step, spell_len)
                still_auto = in_s
            eff_off = np.where(need_auto, spell_len % me_months_int, eff_off)
        eff_off = np.where(me_active, np.maximum(eff_off, 0), 0)

    cur_mn_exp64 = _b14_with_res64(
        person("medicaid_ltss_medically_needy_expenses", period),
        person("medicaid_ltss_medically_needy_expenses_precision_residual", period),
    )
    cur_inc_fac64 = _b14_with_res64(
        person("medicaid_ltss_incurred_facility_care_expenses", period),
        person(
            "medicaid_ltss_incurred_facility_care_expenses_precision_residual", period
        ),
    )
    me_nf_fac_total64 = np.zeros(person.count, dtype=np.float64)
    me_nf_nonfac_exp64 = cur_mn_exp64.copy()
    me_cum_mn_exp64 = cur_mn_exp64 + cur_inc_fac64
    me_cpl_cum_mn_exp64 = person.marital_unit.sum(me_cum_mn_exp64)
    me_cpl_nf_nonfac64 = person.marital_unit.sum(cur_mn_exp64)

    if sim_me is not None and np.any(me_active):
        exp_h_me = person.get_holder("medicaid_ltss_medically_needy_expenses")
        exp_res_h_me = person.get_holder(
            "medicaid_ltss_medically_needy_expenses_precision_residual"
        )
        fac_h_me = person.get_holder("medicaid_ltss_incurred_facility_care_expenses")
        fac_res_h_me = person.get_holder(
            "medicaid_ltss_incurred_facility_care_expenses_precision_residual"
        )
        coc_h_me = person.get_holder("medicaid_ltss_cost_of_care")
        exp_in_ps = (
            set(exp_h_me.get_input_periods(branch_name=bn_me))
            if exp_h_me is not None
            else set()
        )
        fac_in_ps = (
            set(fac_h_me.get_input_periods(branch_name=bn_me))
            if fac_h_me is not None
            else set()
        )
        coc_in_ps = (
            set(coc_h_me.get_input_periods(branch_name=bn_me))
            if coc_h_me is not None
            else set()
        )

        def _me_month_exp_pair64(p_chk):
            nf_m = np.zeros(person.count, dtype=np.float64)
            fac_m = np.zeros(person.count, dtype=np.float64)
            if exp_h_me is not None and p_chk in exp_in_ps:
                arr_a = exp_h_me.get_array(p_chk, branch_name=bn_me)
                if arr_a is not None:
                    res_a = (
                        exp_res_h_me.get_array(p_chk, branch_name=bn_me)
                        if exp_res_h_me is not None
                        else None
                    )
                    nf_m = (
                        _b14_with_res64(arr_a, res_a)
                        if res_a is not None
                        else _b14_recover_cents(
                            np.maximum(np.asarray(arr_a, dtype=np.float32), 0.0)
                        )
                    )
            if fac_h_me is not None and p_chk in fac_in_ps:
                arr_f = fac_h_me.get_array(p_chk, branch_name=bn_me)
                if arr_f is not None:
                    res_f = (
                        fac_res_h_me.get_array(p_chk, branch_name=bn_me)
                        if fac_res_h_me is not None
                        else None
                    )
                    fac_m = (
                        _b14_with_res64(arr_f, res_f)
                        if res_f is not None
                        else _b14_recover_cents(
                            np.maximum(np.asarray(arr_f, dtype=np.float32), 0.0)
                        )
                    )
            return nf_m, fac_m

        # 1. Anchored 6-month nursing-facility projection & in-block non-facility bills.
        nf_active = me_active & ~is_hosp
        if np.any(nf_active):
            for off_v in {int(eff_off[i]) for i in np.flatnonzero(nf_active)}:
                row_nf = nf_active & (eff_off == off_v)
                b_start = period.offset(-off_v, "month") if off_v > 0 else period
                coc_exp_0 = np.asarray(
                    person("medicaid_ltss_cost_of_care_explicit_marker", b_start),
                    dtype=bool,
                )
                coc_0 = np.where(
                    coc_exp_0,
                    _b14_with_res64(
                        person("medicaid_ltss_cost_of_care", b_start),
                        person(
                            "medicaid_ltss_cost_of_care_precision_residual", b_start
                        ),
                    ),
                    0.0,
                )
                blk_fac = np.zeros(person.count, dtype=np.float64)
                blk_nf_exp = np.zeros(person.count, dtype=np.float64)
                for m_off in range(me_months_int):
                    p_m = b_start.offset(m_off, "month") if m_off > 0 else b_start
                    inc_fac_m = _b14_with_res64(
                        person("medicaid_ltss_incurred_facility_care_expenses", p_m),
                        person(
                            "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                            p_m,
                        ),
                    )
                    is_h_m = np.asarray(
                        person("medicaid_ltss_is_hospital_inpatient", p_m), dtype=bool
                    )
                    if m_off == 0:
                        proj_m = np.where(is_h_m, 0.0, coc_0)
                    elif p_m in coc_in_ps:
                        coc_exp_m = np.asarray(
                            person("medicaid_ltss_cost_of_care_explicit_marker", p_m),
                            dtype=bool,
                        )
                        coc_m_val = _b14_with_res64(
                            person("medicaid_ltss_cost_of_care", p_m),
                            person(
                                "medicaid_ltss_cost_of_care_precision_residual", p_m
                            ),
                        )
                        proj_m = np.where(
                            is_h_m, 0.0, np.where(coc_exp_m, coc_m_val, coc_0)
                        )
                    else:
                        proj_m = np.where(is_h_m, 0.0, coc_0)
                    blk_fac = blk_fac + np.where(inc_fac_m > 0.0, inc_fac_m, proj_m)
                    if p_m.start <= period.start:
                        nf_m_e, _ = _me_month_exp_pair64(p_m)
                        blk_nf_exp = blk_nf_exp + nf_m_e
                me_nf_fac_total64 = np.where(row_nf, blk_fac, me_nf_fac_total64)
                me_nf_nonfac_exp64 = np.where(row_nf, blk_nf_exp, me_nf_nonfac_exp64)
            me_cpl_nf_nonfac64 = person.marital_unit.sum(me_nf_nonfac_exp64)

        # 2. Acute hospital in-block bill accumulation + ME-20-0005 p. 21 § C.2.c
        #    prior-block carryover against the PRIOR block's OWN deductible
        #    (carrying full unused prior bills if prior_sum < prior_ded, or the
        #    unpaid remainder max(prior_sum - prior_ded, 0) if prior_sum >= prior_ded).
        hosp_active = me_active & is_hosp
        if np.any(hosp_active) and (exp_in_ps or fac_in_ps):
            still_cont = hosp_active.copy()
            for k_back in range(1, me_months_int):
                in_win = still_cont & (eff_off >= k_back)
                if not np.any(in_win):
                    break
                p_prev = period.offset(-k_back, "month")
                prev_set = person("medicaid_ltss_setting", p_prev)
                in_win = in_win & (prev_set == settings.INSTITUTIONAL)
                still_cont = np.where(eff_off >= k_back, in_win, still_cont)
                if np.any(in_win) and (p_prev in exp_in_ps or p_prev in fac_in_ps):
                    nf_p, fac_p = _me_month_exp_pair64(p_prev)
                    me_cum_mn_exp64 = np.where(
                        in_win,
                        me_cum_mn_exp64 + nf_p + fac_p,
                        me_cum_mn_exp64,
                    )
            me_cpl_cum_mn_exp64 = person.marital_unit.sum(me_cum_mn_exp64)
            for off_v in {int(eff_off[i]) for i in np.flatnonzero(hosp_active)}:
                row_m = hosp_active & (eff_off == off_v)
                prior_block_end_off = off_v + 1
                prior_start_off = prior_block_end_off + me_months_int - 1
                prior_sum = np.zeros(person.count, dtype=np.float64)
                for pb in range(
                    prior_block_end_off, prior_block_end_off + me_months_int
                ):
                    p_old = period.offset(-pb, "month")
                    if p_old in exp_in_ps or p_old in fac_in_ps:
                        nf_o, fac_o = _me_month_exp_pair64(p_old)
                        prior_sum = prior_sum + nf_o + fac_o
                cpl_prior_sum = person.marital_unit.sum(prior_sum)
                if not np.any(row_m & ((prior_sum > 0.0) | (cpl_prior_sum > 0.0))):
                    continue
                # Compute the PRIOR 6-month block's own deductible month-by-month.
                # If a prior stay only has inputs starting mid-block (e.g., June
                # only before an explicit July block reset), project the first
                # institutional month's monthly deductible across the earlier
                # unpopulated months of that 6-month block (matching ME's 6-month
                # prospective deductible calculation).
                prior_ded_ind = np.zeros(person.count, dtype=np.float64)
                prior_ded_cpl = np.zeros(person.count, dtype=np.float64)
                p_pr_start = period.offset(-prior_start_off, "month")
                pr_m_ded_ind_list = []
                pr_m_ded_cpl_list = []
                pr_m_inst_list = []
                for m_pr in range(me_months_int):
                    p_pr = p_pr_start.offset(m_pr, "month") if m_pr > 0 else p_pr_start
                    try:
                        p_pr_me = parameters(
                            p_pr
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.me.medically_needy
                        pr_pil_i = float(p_pr_me.income_level)
                        pr_pil_c = float(p_pr_me.income_level_couple)
                        pr_sd_i = float(p_pr_me.state_disregard_individual)
                        pr_sd_c = float(p_pr_me.state_disregard_couple)
                    except Exception:
                        pr_pil_i = me_pil_ind
                        pr_pil_c = me_pil_cpl
                        pr_sd_i = me_st_dis_ind
                        pr_sd_c = me_st_dis_cpl
                    pr_parts = _me_month_income_parts64(p_pr)
                    pr_ci_i, pr_ci_c = _me_abd_ci_from_parts(*pr_parts)
                    pr_m_ded_ind_list.append(
                        np.maximum(np.maximum(pr_ci_i - pr_sd_i, 0.0) - pr_pil_i, 0.0)
                    )
                    pr_m_ded_cpl_list.append(
                        np.maximum(np.maximum(pr_ci_c - pr_sd_c, 0.0) - pr_pil_c, 0.0)
                    )
                    pr_m_inst_list.append(
                        person("medicaid_ltss_setting", p_pr) == settings.INSTITUTIONAL
                    )
                anchor_ind = np.zeros(person.count, dtype=np.float64)
                anchor_cpl = np.zeros(person.count, dtype=np.float64)
                has_anchor = np.zeros(person.count, dtype=bool)
                for m_pr in range(me_months_int):
                    newly = (~has_anchor) & pr_m_inst_list[m_pr]
                    if np.any(newly):
                        anchor_ind = np.where(
                            newly, pr_m_ded_ind_list[m_pr], anchor_ind
                        )
                        anchor_cpl = np.where(
                            newly, pr_m_ded_cpl_list[m_pr], anchor_cpl
                        )
                        has_anchor |= newly
                for m_pr in range(me_months_int):
                    prior_ded_ind = prior_ded_ind + np.where(
                        pr_m_inst_list[m_pr],
                        pr_m_ded_ind_list[m_pr],
                        anchor_ind,
                    )
                    prior_ded_cpl = prior_ded_cpl + np.where(
                        pr_m_inst_list[m_pr],
                        pr_m_ded_cpl_list[m_pr],
                        anchor_cpl,
                    )
                ind_carry = np.where(
                    np.round(prior_sum, 6) < np.round(prior_ded_ind, 6),
                    prior_sum,
                    np.maximum(prior_sum - prior_ded_ind, 0.0),
                )
                cpl_carry = np.where(
                    np.round(cpl_prior_sum, 6) < np.round(prior_ded_cpl, 6),
                    cpl_prior_sum,
                    np.maximum(cpl_prior_sum - prior_ded_cpl, 0.0),
                )
                me_cum_mn_exp64 = np.where(
                    row_m & (ind_carry > 0.0),
                    me_cum_mn_exp64 + ind_carry,
                    me_cum_mn_exp64,
                )
                me_cpl_cum_mn_exp64 = np.where(
                    row_m & (cpl_carry > 0.0),
                    me_cpl_cum_mn_exp64 + cpl_carry,
                    me_cpl_cum_mn_exp64,
                )

    me_net_ind64 = np.where(
        is_hosp,
        np.maximum(me_abd_ind_ci64 - me_st_dis_ind, 0.0),
        me_abd_ind_ci64,
    )
    me_ded_ind64 = me_months * np.maximum(me_net_ind64 - me_pil_ind, 0.0)
    me_offset_ind64 = np.where(
        is_hosp,
        me_cum_mn_exp64,
        me_nf_fac_total64 + me_nf_nonfac_exp64,
    )
    me_ind_mn_ok = me_under_priv_cap & (
        np.round(me_ded_ind64, 6) <= np.round(me_offset_ind64, 6)
    )

    me_cpl_net64 = np.where(
        is_hosp,
        np.maximum(me_abd_cpl_ci64 - me_st_dis_cpl, 0.0),
        me_abd_cpl_ci64,
    )
    me_ded_cpl64 = me_months * np.maximum(me_cpl_net64 - me_pil_cpl, 0.0)
    me_offset_cpl64 = np.where(
        is_hosp,
        me_cpl_cum_mn_exp64,
        person.marital_unit.sum(me_nf_fac_total64) + me_cpl_nf_nonfac64,
    )
    me_cpl_mn_ok = me_cpl_priv_ok & (
        np.round(me_ded_cpl64, 6) <= np.round(me_offset_cpl64, 6)
    )

    ind_res64 = _b14_ind_res_row64(person, period, sim_me, bn_me)
    me_ind_sav = np.minimum(
        np.maximum(
            _b14_recover_cents(person("me_medicaid_ltss_excluded_savings", period)),
            0.0,
        ),
        float(p_cur.me.resources.savings_exclusion_individual),
    )
    me_cpl_sav = np.minimum(
        person.marital_unit.sum(
            np.maximum(
                _b14_recover_cents(person("me_medicaid_ltss_excluded_savings", period)),
                0.0,
            )
        ),
        float(p_cur.me.resources.savings_exclusion_couple),
    )
    me_ind_res_ok = np.round(ind_res64, 6) <= np.round(
        float(p_cur.me.resources.individual) + me_ind_sav, 6
    )
    me_cpl_res_ok = np.round(person.marital_unit.sum(ind_res64), 6) <= np.round(
        float(p_cur.me.resources.couple) + me_cpl_sav, 6
    )
    me_ind_inc_ok = me_ind_special_ok | me_ind_mn_ok
    me_ind_both = me_ind_inc_ok & me_ind_res_ok
    # Approved ME-20-0005 p. 11: same-room spouses choose ONE coherent living
    # arrangement (individual vs couple) across pathway, income, and resources.
    me_choose_ind = me_is_couple & me_ind_both
    return {
        "me_is_couple": me_is_couple,
        "me_choose_ind": me_choose_ind,
        "me_gross64": me_gross64,
        "me_cpl_gross64": me_cpl_gross64,
        "me_under_priv_cap": me_under_priv_cap,
        "me_ind_special_ok": me_ind_special_ok,
        "me_cpl_special_ok": me_cpl_special_ok,
        "me_ind_mn_ok": me_ind_mn_ok,
        "me_cpl_mn_ok": me_cpl_mn_ok,
        "me_ind_res_ok": me_ind_res_ok,
        "me_cpl_res_ok": me_cpl_res_ok,
    }
