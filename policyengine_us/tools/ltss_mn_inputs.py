"""Precision residual capture and sparse override preprocessing for LTSS MN inputs."""

import inspect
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
_IN_INVALIDATION = ContextVar("_ltss_mn_in_invalidation", default=False)
_LTSS_RATE_SEQ = 0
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
    "ut_medicaid_ltss_private_pay_rate": (
        "ut_medicaid_ltss_private_pay_rate_precision_residual"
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
    "me_medicaid_ltss_private_pay_facility_rate": (
        "me_medicaid_ltss_private_pay_facility_rate_precision_residual"
    ),
    "il_medicaid_ltss_prior_csra_award": (
        "il_medicaid_ltss_prior_csra_award_precision_residual"
    ),
    "il_medicaid_ltss_private_pay_facility_rate": (
        "il_medicaid_ltss_private_pay_facility_rate_precision_residual"
    ),
    "ct_medicaid_ltss_private_pay_facility_rate": (
        "ct_medicaid_ltss_private_pay_facility_rate_precision_residual"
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
    "medicaid_ltss_cost_of_care": "medicaid_ltss_cost_of_care_precision_residual",
    "ma_medicaid_ltss_six_month_deductible_bills": (
        "ma_medicaid_ltss_six_month_deductible_bills_precision_residual"
    ),
    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
    ),
    "medicaid_ltss_countable_income_override": (
        "medicaid_ltss_countable_income_override_precision_residual"
    ),
    "medicaid_ltss_countable_income": (
        "medicaid_ltss_countable_income_precision_residual"
    ),
    "va_medicaid_ltss_home_tax_assessed_value": (
        "va_medicaid_ltss_home_tax_assessed_value_precision_residual"
    ),
    "ca_medicaid_ltss_home_assessed_value": (
        "ca_medicaid_ltss_home_assessed_value_precision_residual"
    ),
    "ca_medicaid_ltss_couple_countable_resources_at_application": (
        "ca_medicaid_ltss_couple_countable_resources_at_application_precision_residual"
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
    "medicaid_ltss_qit_adjusted_unearned_income": (
        "medicaid_ltss_qit_adjusted_unearned_income_precision_residual"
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
    "medicaid_ltss_home_ownership_share",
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


def _should_invalidate_ltss(var_name, sim=None):
    if var_name.endswith("_precision_residual") or var_name.endswith(
        "_explicit_marker"
    ):
        return False
    if sim is None or not _has_cached_ltss(sim):
        return False
    if getattr(sim, "_calculations_in_flight", 0) > 0:
        return False
    return True


COUNTABLE_INCOME_VAR = "medicaid_ltss_countable_income"
COUNTABLE_INCOME_OVERRIDE_VAR = "medicaid_ltss_countable_income_override"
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
INDIVIDUAL_COUNTABLE_INCOME_VAR = "medicaid_ltss_individual_countable_income"
INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR = (
    "medicaid_ltss_individual_countable_income_override"
)
INDIVIDUAL_COUNTABLE_INCOME_MARKER_VAR = (
    "medicaid_ltss_individual_countable_income_explicit_marker"
)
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

_YEAR_MARKER_VARS = (
    AGE_VAR,
    ABD_VAR,
    MC_ELIG_VAR,
    MC_ENR_VAR,
    SSI_SGA_VAR,
    SSI_DIS_VAR,
    SS_VAR,
    *SS_COMPONENT_VARS,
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
    **{c_v: SS_MARKER_VAR for c_v in SS_COMPONENT_VARS},
    CR_VAR: CR_MARKER_VAR,
    CS_CR_VAR: CS_CR_MARKER_VAR,
    CSRA_VAR: CSRA_MARKER_VAR,
    COUNTABLE_INCOME_VAR: COUNTABLE_INCOME_MARKER_VAR,
    INDIVIDUAL_COUNTABLE_INCOME_VAR: INDIVIDUAL_COUNTABLE_INCOME_MARKER_VAR,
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
        if isinstance(ss_set_r, (set, frozenset)):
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
            if isinstance(_rt_rep_ss, (set, frozenset)) and any(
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
        has_supplied_ann = row_has_by | row_has_age
        ma_cal_arr = ma_arr
        if calendar_month_attainment and np.any(
            row_has_ma & (~has_supplied_ann) & has_bm & (cm == bm_arr)
        ):
            ma_in_ps_set = set(ma_h.get_input_periods(branch_name=branch_name))
            p_next_ma = p_target.offset(1, "month")
            p_prev_ma = p_target.offset(-1, "month")
            next_steps_up = np.zeros(person.count, dtype=bool)
            if p_next_ma in ma_in_ps_set:
                next_ma_raw = ma_h.get_array(p_next_ma, branch_name=branch_name)
                if next_ma_raw is not None:
                    next_ma64 = np.asarray(next_ma_raw, dtype=np.float64)
                    next_steps_up = np.floor(next_ma64) == (np.floor(ma_arr) + 1.0)
            prev_same_midmonth = np.zeros(person.count, dtype=bool)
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
                & (cm == bm_arr)
                & (next_steps_up | prev_same_midmonth)
            )
            ma_cal_arr = np.where(bump_ma, np.floor(ma_arr) + 1.0, ma_arr)
        use_ma_row = row_has_ma & (
            ~(calendar_month_attainment & has_bm & has_supplied_ann)
        )
        eff_age = np.where(use_ma_row, ma_cal_arr, ann_age)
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
        or getattr(cv, "uprating", None) != getattr(bv, "uprating", None)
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
    if sim is not None:
        v_obj = sim.tax_benefit_system.variables.get(var_name)
        if v_obj is not None and (
            getattr(v_obj, "is_neutralized", False)
            or getattr(v_obj, "is_deleted", False)
        ):
            dv = float(getattr(v_obj, "default_value", 0.0) or 0.0)
            return np.full(person.count, dv, dtype=np.float64)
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
    called_vars=None,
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

    def _make_sparse_group_proxy(grp_pop, _visiting=frozenset()):
        class _SparseMembersProxy:
            def __init__(self, members_proj, p_proxy):
                self._members_proj = members_proj
                self._p_proxy = p_proxy

            def __getattr__(self, attr):
                return getattr(self._members_proj, attr)

            def __call__(
                self, variable_name, period=None, options=None, *a_req, **kw_req
            ):
                return self._p_proxy(variable_name, period, options, *a_req, **kw_req)

        class _SparseGroupProxy:
            def __init__(self, wrapped_grp):
                self._wrapped = wrapped_grp

            @property
            def members(self):
                return _SparseMembersProxy(
                    self._wrapped.members,
                    _make_sparse_proxy(person, _visiting=_visiting),
                )

            def __getattr__(self, attr):
                val = getattr(self._wrapped, attr)
                if (
                    attr in sim.populations
                    and callable(val)
                    and (
                        hasattr(val, "project")
                        or hasattr(val, "transform_and_bubble_up")
                    )
                ):
                    grp_p = _make_sparse_group_proxy(
                        sim.populations[attr], _visiting=_visiting
                    )

                    class _SparseProjectorProxy:
                        def __init__(self, proj, g_prx):
                            self._proj = proj
                            self._g_prx = g_prx

                        def __getattr__(self, a_name):
                            return getattr(self._proj, a_name)

                        def __call__(
                            self,
                            variable_name,
                            period=None,
                            options=None,
                            *a_p,
                            **kw_p,
                        ):
                            _res_g = self._g_prx(
                                variable_name, period, options, *a_p, **kw_p
                            )
                            if hasattr(self._proj, "transform_and_bubble_up"):
                                return self._proj.transform_and_bubble_up(_res_g)
                            return self._proj.project(_res_g)

                    return _SparseProjectorProxy(val, grp_p)
                return val

            def __call__(
                self, variable_name, period=None, options=None, *a_req, **kw_req
            ):
                if (
                    period is not None
                    and not a_req
                    and not kw_req
                    and variable_name not in _visiting
                ):
                    gv = tbs.variables.get(variable_name)
                    if gv is not None:
                        gp = (
                            pe_periods.period(period)
                            if not isinstance(period, pe_periods.Period)
                            else period
                        )
                        gv_ek = getattr(getattr(gv, "entity", None), "key", None)
                        # Batch 10 R30 P2 #1: direct Household aggregation of a
                        # member-entity variable (e.g., household("var", period)
                        # or declarative Household adds over person variables).
                        if gv_ek == person.entity.key:
                            p_proxy = _make_sparse_proxy(person, _visiting=_visiting)
                            mem_arr = np.asarray(
                                p_proxy(variable_name, gp, options=options)
                            )
                            return self._wrapped.sum(mem_arr)
                        if gv_ek == self._wrapped.entity.key and options is None:
                            # Batch 10 R30/R31/R36 P2 #2: normalize period
                            # between YEAR and MONTH matching native Core
                            # (YEAR var on MONTH -> this_year; MONTH STOCK/non-
                            # FLOW var on YEAR -> December subperiod).
                            from policyengine_core.model_api import (
                                QuantityType as _QT_gp,
                            )

                            gv_dp = getattr(gv, "definition_period", None)
                            gh = self._wrapped.get_holder(variable_name)
                            _gh_in_ps = (
                                set(gh.get_input_periods(branch_name=branch_name))
                                if gh is not None
                                else set()
                            )
                            if gp in _gh_in_ps:
                                return self._wrapped(
                                    variable_name, gp, options, *a_req, **kw_req
                                )
                            if (
                                gv_dp == pe_periods.MONTH
                                and gp.unit == pe_periods.YEAR
                                and getattr(gv, "quantity_type", None) == _QT_gp.FLOW
                            ):
                                _g_flow_acc = None
                                for _mp_g in gp.get_subperiods(pe_periods.MONTH):
                                    _m_v = np.asarray(self(variable_name, _mp_g))
                                    if _m_v.dtype == bool:
                                        _m_v = _m_v.astype(np.int64)
                                    _g_flow_acc = (
                                        _m_v
                                        if _g_flow_acc is None
                                        else (_g_flow_acc + _m_v)
                                    )
                                return _g_flow_acc
                            if gv_dp == pe_periods.YEAR and gp.unit != pe_periods.YEAR:
                                gp_eff = gp.this_year
                            elif (
                                gv_dp == pe_periods.MONTH
                                and gp.unit == pe_periods.YEAR
                                and getattr(gv, "quantity_type", None) != _QT_gp.FLOW
                            ):
                                gp_eff = gp.get_subperiods(pe_periods.MONTH)[-1]
                            else:
                                gp_eff = gp
                            g_dir = gp_eff in _gh_in_ps
                            g_end = getattr(gv, "end", None)
                            g_past = g_end is not None and str(g_end) < str(
                                gp_eff.start
                            )
                            g_abol = is_var_abolished(
                                parameters, gp, variable_name
                            ) or is_var_abolished(parameters, gp_eff, variable_name)
                            if getattr(gv, "is_neutralized", False):
                                return gh.default_array()
                            if (not g_dir) and (not g_past) and (not g_abol):
                                g_fn = gv.get_formula(gp_eff)
                                g_adds = getattr(gv, "adds", None)
                                g_subs = getattr(gv, "subtracts", None)
                                if (
                                    g_fn is not None
                                    or g_adds is not None
                                    or g_subs is not None
                                ):
                                    g_proxy = _make_sparse_group_proxy(
                                        self._wrapped,
                                        _visiting=_visiting | {variable_name},
                                    )
                                    g_dtype = (
                                        bool
                                        if getattr(gv, "value_type", None) is bool
                                        else getattr(gv, "dtype", np.float32)
                                    )
                                    g_df = getattr(gv, "defined_for", None)
                                    g_mask = None
                                    if g_df is not None:
                                        gdf_v = tbs.variables.get(g_df)
                                        if (
                                            gdf_v is not None
                                            and getattr(
                                                getattr(gdf_v, "entity", None),
                                                "key",
                                                None,
                                            )
                                            == self._wrapped.entity.key
                                        ):
                                            g_m_raw = np.asarray(g_proxy(g_df, gp_eff))
                                        else:
                                            g_m_raw = np.asarray(
                                                sim.calculate(
                                                    g_df,
                                                    gp_eff,
                                                    map_to=self._wrapped.entity.key,
                                                )
                                            )
                                        g_mask = (
                                            g_m_raw.astype(bool)
                                            if g_m_raw.dtype == bool
                                            else (g_m_raw > 0)
                                        )
                                    from policyengine_core.enums import (
                                        Enum as _PEEnum_g,
                                        EnumArray as _PEEnumArray_g,
                                    )

                                    g_is_enum = (
                                        getattr(gv, "value_type", None) is _PEEnum_g
                                    )
                                    if g_mask is not None and not np.any(g_mask):
                                        g_arr = (
                                            gh.default_array()
                                            if g_is_enum and gh is not None
                                            else np.full(
                                                self._wrapped.count,
                                                gv.default_value,
                                                dtype=g_dtype,
                                            )
                                        )
                                    elif g_fn is not None:
                                        n_pg = len(inspect.signature(g_fn).parameters)
                                        g_out = (
                                            g_fn(g_proxy, gp_eff)
                                            if n_pg == 2
                                            else g_fn(g_proxy, gp_eff, parameters)
                                        )
                                        if g_is_enum:
                                            if isinstance(g_out, _PEEnumArray_g):
                                                g_arr = g_out
                                            else:
                                                g_arr = sim._cast_formula_result(
                                                    g_out, gv
                                                )
                                        else:
                                            g_arr = np.broadcast_to(
                                                np.asarray(g_out, dtype=g_dtype),
                                                (self._wrapped.count,),
                                            ).copy()
                                    else:
                                        from policyengine_core.model_api import (
                                            ADD,
                                            QuantityType,
                                        )

                                        def _resolve_g_terms(spec):
                                            if not spec:
                                                return []
                                            if isinstance(spec, str):
                                                node = parameters(gp_eff)
                                                for part in spec.split("."):
                                                    node = getattr(node, part)
                                                return (
                                                    list(node)
                                                    if isinstance(
                                                        node, (list, tuple, set)
                                                    )
                                                    else [node]
                                                )
                                            return list(spec)

                                        g_acc_dtype = (
                                            np.float32
                                            if (
                                                g_dtype is bool
                                                or np.dtype(g_dtype) == np.float32
                                            )
                                            else np.float64
                                        )
                                        g_tot = np.zeros(
                                            self._wrapped.count, dtype=g_acc_dtype
                                        )
                                        for sgn_f, spec in (
                                            (1.0, g_adds),
                                            (-1.0, g_subs),
                                        ):
                                            sgn = g_acc_dtype(sgn_f)
                                            for tn in _resolve_g_terms(spec):
                                                if isinstance(
                                                    tn, (int, float, np.number)
                                                ) and not isinstance(tn, bool):
                                                    g_tot = g_tot + sgn * g_acc_dtype(
                                                        tn
                                                    )
                                                    continue
                                                tv = (
                                                    tbs.variables.get(tn)
                                                    if isinstance(tn, str)
                                                    else None
                                                )
                                                if tv is None and isinstance(tn, str):
                                                    p_node = parameters(gp_eff)
                                                    for part in tn.split("."):
                                                        p_node = getattr(p_node, part)
                                                    g_tot = g_tot + sgn * g_acc_dtype(
                                                        float(p_node)
                                                    )
                                                    continue
                                                if tv is not None and (
                                                    getattr(tv, "is_neutralized", False)
                                                    or is_var_abolished(
                                                        parameters, gp_eff, tn
                                                    )
                                                ):
                                                    tv_def = getattr(
                                                        tv, "default_value", 0.0
                                                    )
                                                    if isinstance(
                                                        tv_def,
                                                        (bool, int, float, np.number),
                                                    ):
                                                        tv_ent_k = getattr(
                                                            getattr(tv, "entity", None),
                                                            "key",
                                                            None,
                                                        )
                                                        if (
                                                            tv_ent_k is not None
                                                            and tv_ent_k
                                                            != self._wrapped.entity.key
                                                            and tv_ent_k
                                                            in sim.populations
                                                        ):
                                                            tv_def_arr = np.full(
                                                                sim.populations[
                                                                    tv_ent_k
                                                                ].count,
                                                                g_acc_dtype(tv_def),
                                                                dtype=g_acc_dtype,
                                                            )
                                                            g_tot = (
                                                                g_tot
                                                                + sgn
                                                                * np.asarray(
                                                                    sim.map_result(
                                                                        tv_def_arr,
                                                                        tv_ent_k,
                                                                        self._wrapped.entity.key,
                                                                    ),
                                                                    dtype=g_acc_dtype,
                                                                )
                                                            )
                                                            continue
                                                        g_tot = (
                                                            g_tot
                                                            + sgn * g_acc_dtype(tv_def)
                                                        )
                                                    continue
                                                t_p = gp_eff
                                                t_opts = None
                                                if (
                                                    tv is not None
                                                    and getattr(
                                                        tv,
                                                        "definition_period",
                                                        None,
                                                    )
                                                    == pe_periods.MONTH
                                                    and gp_eff.unit == pe_periods.YEAR
                                                ):
                                                    if (
                                                        getattr(
                                                            tv,
                                                            "quantity_type",
                                                            None,
                                                        )
                                                        == QuantityType.FLOW
                                                    ):
                                                        t_opts = [ADD]
                                                    else:
                                                        t_p = gp_eff.get_subperiods(
                                                            pe_periods.MONTH
                                                        )[-1]
                                                tv_ent_k = (
                                                    getattr(
                                                        getattr(tv, "entity", None),
                                                        "key",
                                                        None,
                                                    )
                                                    if tv is not None
                                                    else None
                                                )
                                                if (
                                                    tv_ent_k is not None
                                                    and tv_ent_k
                                                    != self._wrapped.entity.key
                                                ):
                                                    if tv_ent_k == "person":
                                                        _sub_p = _make_sparse_proxy(
                                                            person,
                                                            _visiting=_visiting
                                                            | {variable_name},
                                                        )
                                                        _sub_arr = np.asarray(
                                                            _sub_p(
                                                                tn,
                                                                t_p,
                                                                options=t_opts,
                                                            ),
                                                            dtype=g_acc_dtype,
                                                        )
                                                    elif tv_ent_k in sim.populations:
                                                        _sub_g = (
                                                            _make_sparse_group_proxy(
                                                                sim.populations[
                                                                    tv_ent_k
                                                                ],
                                                                _visiting=_visiting
                                                                | {variable_name},
                                                            )
                                                        )
                                                        _sub_arr = np.asarray(
                                                            _sub_g(
                                                                tn,
                                                                t_p,
                                                                options=t_opts,
                                                            ),
                                                            dtype=g_acc_dtype,
                                                        )
                                                    else:
                                                        _sub_arr = np.asarray(
                                                            sim.calculate(
                                                                tn,
                                                                t_p,
                                                                decode_enums=False,
                                                            ),
                                                            dtype=g_acc_dtype,
                                                        )
                                                    g_tot = g_tot + sgn * np.asarray(
                                                        sim.map_result(
                                                            _sub_arr,
                                                            tv_ent_k,
                                                            self._wrapped.entity.key,
                                                        ),
                                                        dtype=g_acc_dtype,
                                                    )
                                                else:
                                                    g_tot = g_tot + sgn * np.asarray(
                                                        g_proxy(
                                                            tn, t_p, options=t_opts
                                                        ),
                                                        dtype=g_acc_dtype,
                                                    )
                                        g_arr = (
                                            (g_tot != 0).astype(bool)
                                            if g_dtype is bool
                                            else g_tot.astype(g_dtype)
                                        )
                                    if g_mask is not None:
                                        if g_is_enum and isinstance(
                                            g_arr, _PEEnumArray_g
                                        ):
                                            _def_ea = (
                                                gh.default_array()
                                                if gh is not None
                                                else gv.possible_values.encode(
                                                    np.full(
                                                        self._wrapped.count,
                                                        gv.default_value,
                                                    )
                                                )
                                            )
                                            g_arr = _PEEnumArray_g(
                                                np.where(
                                                    g_mask,
                                                    np.asarray(g_arr),
                                                    np.asarray(_def_ea),
                                                ),
                                                gv.possible_values,
                                            )
                                        else:
                                            g_arr = np.where(
                                                g_mask, g_arr, gv.default_value
                                            ).astype(g_dtype)
                                    if (
                                        gv_dp == pe_periods.YEAR
                                        and gp.unit == pe_periods.MONTH
                                        and gp_eff.unit == pe_periods.YEAR
                                        and g_dtype is not bool
                                    ):
                                        from policyengine_core.model_api import (
                                            QuantityType as _QT_g,
                                        )

                                        if (
                                            getattr(gv, "quantity_type", None)
                                            == _QT_g.FLOW
                                        ):
                                            g_flow_dtype = (
                                                np.float64
                                                if np.issubdtype(
                                                    np.dtype(g_dtype), np.integer
                                                )
                                                else g_dtype
                                            )
                                            g_arr = (
                                                (
                                                    g_arr.astype(np.float64)
                                                    * float(gp.size)
                                                )
                                                / 12.0
                                            ).astype(g_flow_dtype)
                                    return g_arr
                return self._wrapped(variable_name, period, options, *a_req, **kw_req)

        return _SparseGroupProxy(grp_pop)

    def _eval_defined_for(def_for_name, eval_period=None, _visiting=frozenset()):
        p_df = target_period if eval_period is None else eval_period
        if def_for_name in _SPARSE_SIBLINGS and def_for_name != var_name:
            sub_df = eval_reformed_sparse_var_core(
                person,
                p_df,
                parameters,
                def_for_name,
                branch_name=branch_name,
                nonnegative=False,
            )
            if sub_df is not None:
                return sub_df > 0
        df_proxy = _make_sparse_proxy(person, _visiting=_visiting)
        df_v_obj = tbs.variables.get(def_for_name)
        df_ek = getattr(getattr(df_v_obj, "entity", None), "key", None)
        if df_ek and df_ek != person.entity.key and hasattr(person, df_ek):
            grp_pop = sim.populations.get(df_ek)
            proj = getattr(person, df_ek, None)
            if (
                grp_pop is not None
                and proj is not None
                and df_v_obj is not None
                and def_for_name not in _visiting
            ):
                grp_proxy = _make_sparse_group_proxy(grp_pop, _visiting=_visiting)
                df_raw = proj.project(grp_proxy(def_for_name, p_df))
            else:
                df_raw = getattr(df_proxy, df_ek)(def_for_name, p_df)
        else:
            df_raw = df_proxy(def_for_name, p_df)
        df_arr = np.asarray(df_raw)
        return df_arr.astype(bool) if df_arr.dtype == bool else (df_arr > 0)

    def _make_sparse_proxy(ent_obj, _visiting=frozenset()):
        class _SparseAwareEntity:
            def __init__(self, wrapped):
                self._wrapped = wrapped

            def __getattr__(self, attr):
                val = getattr(self._wrapped, attr)
                if (
                    attr in sim.populations
                    and callable(val)
                    and (
                        hasattr(val, "project")
                        or hasattr(val, "transform_and_bubble_up")
                    )
                ):
                    grp_p = _make_sparse_group_proxy(
                        sim.populations[attr], _visiting=_visiting
                    )

                    class _SparseProjectorProxy:
                        def __init__(self, proj, g_prx):
                            self._proj = proj
                            self._g_prx = g_prx

                        def __getattr__(self, a_name):
                            return getattr(self._proj, a_name)

                        def __call__(
                            self,
                            variable_name,
                            period=None,
                            options=None,
                            *a_p,
                            **kw_p,
                        ):
                            _res_g = self._g_prx(
                                variable_name, period, options, *a_p, **kw_p
                            )
                            if hasattr(self._proj, "transform_and_bubble_up"):
                                return self._proj.transform_and_bubble_up(_res_g)
                            return self._proj.project(_res_g)

                    return _SparseProjectorProxy(val, grp_p)
                return val

            def __call__(
                self, variable_name, period=None, options=None, *a_req, **kw_req
            ):
                from policyengine_core.model_api import ADD, DIVIDE

                if called_vars is not None and isinstance(variable_name, str):
                    called_vars.add(variable_name)

                has_add = False
                has_divide = False
                has_other_opt = False
                if options is not None:
                    try:
                        has_add = ADD in options
                    except TypeError:
                        has_other_opt = True
                    try:
                        has_divide = DIVIDE in options
                    except TypeError:
                        has_other_opt = True
                    try:
                        for _o in options:
                            if _o != ADD and _o != DIVIDE:
                                has_other_opt = True
                                break
                    except TypeError:
                        # Membership-only options container (no __iter__/__len__)
                        pass

                can_intercept = (
                    period is not None
                    and not a_req
                    and not kw_req
                    and not (has_add and has_divide)
                    and not has_other_opt
                )
                if can_intercept and variable_name != var_name:
                    p_norm = (
                        pe_periods.period(period)
                        if not isinstance(period, pe_periods.Period)
                        else period
                    )
                    sub_v = tbs.variables.get(variable_name)
                    if variable_name in _SPARSE_SIBLINGS and sub_v is not None:
                        from policyengine_core.variables import QuantityType

                        sub_dtype = (
                            bool
                            if getattr(sub_v, "value_type", None) is bool
                            else getattr(sub_v, "dtype", np.float32)
                        )
                        sub_is_stock = (
                            getattr(sub_v, "quantity_type", None) == QuantityType.STOCK
                        )
                        is_valid_add = (
                            has_add
                            and sub_v.definition_period
                            in (pe_periods.DAY, pe_periods.MONTH, pe_periods.YEAR)
                            and pe_periods.unit_weight(sub_v.definition_period)
                            <= pe_periods.unit_weight(p_norm.unit)
                        )
                        is_month_stock_annual = (
                            sub_v.definition_period == pe_periods.MONTH
                            and (not has_add)
                            and p_norm.unit == pe_periods.YEAR
                            and sub_is_stock
                        )
                        is_month_flow_annual = (
                            sub_v.definition_period == pe_periods.MONTH
                            and (not has_add)
                            and (not sub_is_stock)
                            and p_norm.unit == pe_periods.YEAR
                        )
                        if is_valid_add:
                            acc_dtype = np.int64 if sub_dtype is bool else sub_dtype
                            m_tot = np.zeros(person.count, dtype=acc_dtype)
                            any_reformed = False
                            for sub_p in p_norm.get_subperiods(sub_v.definition_period):
                                sr = eval_reformed_sparse_var_core(
                                    self._wrapped,
                                    sub_p,
                                    parameters,
                                    variable_name,
                                    branch_name=branch_name,
                                    nonnegative=False,
                                )
                                if sr is not None:
                                    any_reformed = True
                                    m_tot = m_tot + sr.astype(sub_dtype).astype(
                                        acc_dtype
                                    )
                                else:
                                    m_tot = m_tot + np.asarray(
                                        self._wrapped(variable_name, sub_p),
                                        dtype=sub_dtype,
                                    ).astype(acc_dtype)
                            if any_reformed:
                                return m_tot
                        elif not has_add and not has_divide:
                            if p_norm.unit == pe_periods.YEAR and is_var_abolished(
                                parameters, p_norm, variable_name
                            ):
                                return np.full(
                                    person.count,
                                    getattr(sub_v, "default_value", 0),
                                    dtype=sub_dtype,
                                )
                            if (
                                p_norm.unit == sub_v.definition_period
                                and p_norm.size == 1
                            ):
                                sub_res = eval_reformed_sparse_var_core(
                                    self._wrapped,
                                    p_norm,
                                    parameters,
                                    variable_name,
                                    branch_name=branch_name,
                                    nonnegative=False,
                                )
                                if sub_res is not None:
                                    return sub_res.astype(sub_dtype)
                            elif is_month_stock_annual:
                                last_m = p_norm.get_subperiods(pe_periods.MONTH)[-1]
                                sr_last = eval_reformed_sparse_var_core(
                                    self._wrapped,
                                    last_m,
                                    parameters,
                                    variable_name,
                                    branch_name=branch_name,
                                    nonnegative=False,
                                )
                                if sr_last is not None:
                                    return sr_last.astype(sub_dtype)
                            elif is_month_flow_annual:
                                acc_dtype = np.int64 if sub_dtype is bool else sub_dtype
                                m_tot = np.zeros(person.count, dtype=acc_dtype)
                                any_reformed = False
                                for m_cur in p_norm.get_subperiods(pe_periods.MONTH):
                                    sr = eval_reformed_sparse_var_core(
                                        self._wrapped,
                                        m_cur,
                                        parameters,
                                        variable_name,
                                        branch_name=branch_name,
                                        nonnegative=False,
                                    )
                                    if sr is not None:
                                        any_reformed = True
                                        m_tot = m_tot + sr.astype(sub_dtype).astype(
                                            acc_dtype
                                        )
                                    else:
                                        m_tot = m_tot + np.asarray(
                                            self._wrapped(variable_name, m_cur),
                                            dtype=sub_dtype,
                                        ).astype(acc_dtype)
                                if any_reformed:
                                    return m_tot
                    elif (
                        sub_v is not None
                        and variable_name not in _visiting
                        and not getattr(sub_v, "is_neutralized", False)
                        and not getattr(sub_v, "is_deleted", False)
                        and getattr(sub_v, "entity", None)
                        is getattr(vr, "entity", None)
                    ):
                        # Recursively proxy custom/reformed intermediate variables so
                        # indirect reads of mixed sparse siblings (e.g., helper -> MMMNA)
                        # observe computed rows, respect defined_for, preserve EnumArray
                        # encoding/comparisons and numeric/bool dtypes, keep plain rolling
                        # year start dates, and sum every valid Core ADD subperiod.
                        from policyengine_core.enums import (
                            Enum as CoreEnum,
                            EnumArray,
                        )

                        sub_is_enum = getattr(sub_v, "value_type", None) is CoreEnum
                        sub_dtype = (
                            bool
                            if getattr(sub_v, "value_type", None) is bool
                            else getattr(sub_v, "dtype", np.float32)
                        )
                        sub_default = getattr(sub_v, "default_value", 0)
                        next_visit = _visiting | {variable_name}

                        def _make_sub_default():
                            if sub_is_enum:
                                return sub_v.possible_values.encode(
                                    np.full(person.count, sub_default)
                                )
                            return np.full(person.count, sub_default, dtype=sub_dtype)

                        def _cast_sub_val(val):
                            if val is None:
                                return _make_sub_default()
                            if sub_is_enum:
                                pv = sub_v.possible_values
                                if isinstance(val, EnumArray):
                                    if val.shape == (person.count,):
                                        return val
                                    return EnumArray(
                                        np.broadcast_to(
                                            np.asarray(val), (person.count,)
                                        ).copy(),
                                        pv,
                                    )
                                if isinstance(val, (str, CoreEnum)):
                                    arr = np.full(person.count, val)
                                else:
                                    arr = np.asarray(val)
                                    if arr.ndim == 0:
                                        arr = np.full(person.count, arr.item())
                                    else:
                                        arr = np.broadcast_to(
                                            arr, (person.count,)
                                        ).copy()
                                return pv.encode(arr)
                            return np.broadcast_to(
                                np.asarray(val, dtype=sub_dtype),
                                (person.count,),
                            ).copy()

                        def _eval_intermediate_single(p_one):
                            if is_var_abolished(parameters, p_one, variable_name):
                                return _make_sub_default()
                            sub_h = self._wrapped.get_holder(variable_name)
                            sub_direct = sub_h is not None and (
                                p_one
                                in set(sub_h.get_input_periods(branch_name=branch_name))
                            )
                            sub_end = getattr(sub_v, "end", None)
                            sub_past_end = sub_end is not None and str(sub_end) < str(
                                p_one.start
                            )
                            if sub_direct or sub_past_end:
                                raw_direct = self._wrapped(variable_name, p_one)
                                if sub_is_enum:
                                    return (
                                        raw_direct
                                        if isinstance(raw_direct, EnumArray)
                                        else _cast_sub_val(raw_direct)
                                    )
                                return np.asarray(raw_direct, dtype=sub_dtype)
                            sub_proxy = _make_sparse_proxy(
                                self._wrapped, _visiting=next_visit
                            )
                            sub_def_for = getattr(sub_v, "defined_for", None)
                            sub_df_mask = None
                            if sub_def_for is not None:
                                sub_df_mask = _eval_defined_for(
                                    sub_def_for,
                                    eval_period=p_one,
                                    _visiting=next_visit,
                                )
                                if not np.any(sub_df_mask):
                                    return _make_sub_default()
                            sub_fn = sub_v.get_formula(p_one)
                            sub_adds = getattr(sub_v, "adds", None)
                            sub_subs = getattr(sub_v, "subtracts", None)
                            if sub_fn is not None:
                                n_p_sub = len(inspect.signature(sub_fn).parameters)
                                sub_out = (
                                    sub_fn(sub_proxy, p_one)
                                    if n_p_sub == 2
                                    else sub_fn(sub_proxy, p_one, parameters)
                                )
                                if (
                                    sub_is_enum
                                    and sub_df_mask is not None
                                    and not isinstance(sub_out, EnumArray)
                                ):
                                    if sub_out is None:
                                        sub_out = _make_sub_default()
                                    elif isinstance(sub_out, (str, CoreEnum)):
                                        raw_eo = np.full(
                                            person.count, sub_out, dtype=object
                                        )
                                        sub_out = np.where(
                                            sub_df_mask, raw_eo, sub_default
                                        )
                                    else:
                                        raw_native = np.asarray(sub_out)
                                        if np.issubdtype(raw_native.dtype, np.integer):
                                            if raw_native.ndim == 0:
                                                raw_int = np.full(
                                                    person.count,
                                                    int(raw_native.item()),
                                                    dtype=raw_native.dtype,
                                                )
                                            else:
                                                raw_int = np.broadcast_to(
                                                    raw_native, (person.count,)
                                                ).copy()
                                            sub_out = EnumArray(
                                                np.where(
                                                    sub_df_mask,
                                                    raw_int,
                                                    sub_default.index,
                                                ),
                                                sub_v.possible_values,
                                            )
                                        else:
                                            raw_eo = np.asarray(sub_out, dtype=object)
                                            if raw_eo.ndim == 0:
                                                raw_eo = np.full(
                                                    person.count,
                                                    raw_eo.item(),
                                                    dtype=object,
                                                )
                                            else:
                                                raw_eo = np.broadcast_to(
                                                    raw_eo, (person.count,)
                                                ).copy()
                                            pv_e = sub_v.possible_values
                                            idx_arr = np.empty(
                                                person.count, dtype=np.int64
                                            )
                                            for _ei, _ev in enumerate(raw_eo):
                                                if _ev is None or not bool(
                                                    sub_df_mask[_ei]
                                                ):
                                                    idx_arr[_ei] = sub_default.index
                                                elif isinstance(_ev, CoreEnum):
                                                    idx_arr[_ei] = _ev.index
                                                elif isinstance(_ev, str):
                                                    idx_arr[_ei] = pv_e[_ev].index
                                                else:
                                                    idx_arr[_ei] = int(_ev)
                                            sub_out = EnumArray(idx_arr, pv_e)
                                res_arr = _cast_sub_val(sub_out)
                            elif sub_adds or sub_subs:
                                res_arr = _eval_adds_subtracts_for_var(
                                    sub_v, p_one, _visiting=next_visit
                                ).astype(sub_dtype)
                            else:
                                return None
                            if sub_df_mask is not None:
                                if sub_is_enum:
                                    def_arr = _make_sub_default()
                                    res_arr = EnumArray(
                                        np.where(
                                            sub_df_mask,
                                            np.asarray(res_arr),
                                            np.asarray(def_arr),
                                        ),
                                        sub_v.possible_values,
                                    )
                                else:
                                    res_arr = np.where(
                                        sub_df_mask, res_arr, sub_default
                                    ).astype(sub_dtype)
                            return res_arr

                        from policyengine_core.variables import QuantityType

                        sub_is_stock = (
                            getattr(sub_v, "quantity_type", None) == QuantityType.STOCK
                        )
                        is_inter_valid_add = (
                            has_add
                            and (not sub_is_enum)
                            and sub_v.definition_period
                            in (pe_periods.DAY, pe_periods.MONTH, pe_periods.YEAR)
                            and pe_periods.unit_weight(sub_v.definition_period)
                            <= pe_periods.unit_weight(p_norm.unit)
                        )
                        is_inter_single_enum_add = (
                            has_add
                            and sub_is_enum
                            and sub_v.definition_period
                            in (pe_periods.DAY, pe_periods.MONTH, pe_periods.YEAR)
                            and pe_periods.unit_weight(sub_v.definition_period)
                            <= pe_periods.unit_weight(p_norm.unit)
                            and len(p_norm.get_subperiods(sub_v.definition_period)) == 1
                        )
                        is_inter_stock_annual = (
                            sub_v.definition_period == pe_periods.MONTH
                            and (not has_add)
                            and p_norm.unit == pe_periods.YEAR
                            and sub_is_stock
                        )
                        is_inter_flow_annual = (
                            sub_v.definition_period == pe_periods.MONTH
                            and (not has_add)
                            and (not sub_is_stock)
                            and (not sub_is_enum)
                            and p_norm.unit == pe_periods.YEAR
                        )

                        def _code_consts(code_obj):
                            stack = [code_obj]
                            while stack:
                                co = stack.pop()
                                items = (
                                    getattr(co, "co_consts", ())
                                    if hasattr(co, "co_consts")
                                    else co
                                )
                                for c in items:
                                    if isinstance(c, str):
                                        yield c
                                    elif isinstance(c, (tuple, list, frozenset, set)):
                                        stack.append(c)
                                    elif hasattr(c, "co_consts"):
                                        stack.append(c)

                        def _var_uses_sparse_sibling(vname, p_eval, seen=frozenset()):
                            if vname in seen:
                                return False
                            v_obj = tbs.variables.get(vname)
                            if v_obj is None:
                                return False
                            seen2 = seen | {vname}
                            refs = set()
                            for attr in ("adds", "subtracts"):
                                terms = getattr(v_obj, attr, None)
                                if isinstance(terms, str):
                                    terms = [terms]
                                if isinstance(terms, (list, tuple, set)):
                                    for t in terms:
                                        if not isinstance(t, str):
                                            continue
                                        if t in tbs.variables:
                                            refs.add(t)
                                        elif "." in t:
                                            try:
                                                from policyengine_core.parameters import (
                                                    get_parameter,
                                                )

                                                raw_p = get_parameter(tbs.parameters, t)
                                                for v_entry in (
                                                    getattr(raw_p, "values_list", ())
                                                    or ()
                                                ):
                                                    ev = getattr(v_entry, "value", None)
                                                    if isinstance(ev, str):
                                                        refs.add(ev)
                                                    elif isinstance(ev, (list, tuple)):
                                                        for pv_s in ev:
                                                            if isinstance(pv_s, str):
                                                                refs.add(pv_s)
                                            except Exception:
                                                pass
                                            try:
                                                p_node = parameters(p_eval)
                                                for part in t.split("."):
                                                    p_node = getattr(p_node, part)
                                                if isinstance(p_node, str):
                                                    refs.add(p_node)
                                                elif isinstance(p_node, (list, tuple)):
                                                    for pv_s in p_node:
                                                        if isinstance(pv_s, str):
                                                            refs.add(pv_s)
                                            except Exception:
                                                pass
                            df = getattr(v_obj, "defined_for", None)
                            if isinstance(df, str):
                                refs.add(df)
                            for fn_i in (
                                getattr(v_obj, "formulas", None) or {}
                            ).values():
                                code_i = getattr(fn_i, "__code__", None)
                                if code_i is not None:
                                    for s in _code_consts(code_i):
                                        if s in tbs.variables:
                                            refs.add(s)
                            for r in refs:
                                if r in _SPARSE_SIBLINGS:
                                    return True
                            for r in refs:
                                if _var_uses_sparse_sibling(r, p_eval, seen2):
                                    return True
                            return False

                        def _should_proxy_sub(p_chk):
                            return _is_reformed_in_tbs(
                                tbs, variable_name, p_chk
                            ) or _var_uses_sparse_sibling(variable_name, p_chk)

                        if has_divide:
                            if (
                                sub_v.definition_period == pe_periods.YEAR
                                and (not sub_is_enum)
                                and p_norm.size == 1
                                and p_norm.unit in (pe_periods.MONTH, pe_periods.YEAR)
                            ):
                                yr_p = (
                                    p_norm.this_year
                                    if p_norm.unit == pe_periods.MONTH
                                    else p_norm
                                )
                                if _should_proxy_sub(yr_p):
                                    yr_res = _eval_intermediate_single(yr_p)
                                    if yr_res is not None:
                                        return (
                                            np.asarray(yr_res, dtype=sub_dtype) / 12.0
                                            if p_norm.unit == pe_periods.MONTH
                                            else np.asarray(yr_res, dtype=sub_dtype)
                                        )
                        elif is_inter_single_enum_add:
                            only_sub_p = p_norm.get_subperiods(sub_v.definition_period)[
                                0
                            ]
                            if _should_proxy_sub(only_sub_p):
                                one_res = _eval_intermediate_single(only_sub_p)
                                if one_res is not None:
                                    return one_res
                        elif is_inter_valid_add:
                            acc_dtype = np.int64 if sub_dtype is bool else sub_dtype
                            m_tot = np.zeros(person.count, dtype=acc_dtype)
                            any_reformed = False
                            for sub_p in p_norm.get_subperiods(sub_v.definition_period):
                                if _should_proxy_sub(sub_p):
                                    one_res = _eval_intermediate_single(sub_p)
                                    if one_res is not None:
                                        any_reformed = True
                                        m_tot = m_tot + np.asarray(
                                            one_res, dtype=sub_dtype
                                        ).astype(acc_dtype)
                                    else:
                                        m_tot = m_tot + np.asarray(
                                            self._wrapped(variable_name, sub_p),
                                            dtype=sub_dtype,
                                        ).astype(acc_dtype)
                                else:
                                    m_tot = m_tot + np.asarray(
                                        self._wrapped(variable_name, sub_p),
                                        dtype=sub_dtype,
                                    ).astype(acc_dtype)
                            if any_reformed:
                                return m_tot
                        elif not has_add:
                            if is_var_abolished(parameters, p_norm, variable_name):
                                return _make_sub_default()
                            if (
                                p_norm.unit == sub_v.definition_period
                                and p_norm.size == 1
                                and _should_proxy_sub(p_norm)
                            ):
                                one_res = _eval_intermediate_single(p_norm)
                                if one_res is not None:
                                    return one_res
                            elif (
                                sub_v.definition_period == pe_periods.YEAR
                                and p_norm.unit == pe_periods.MONTH
                                and p_norm.size == 1
                            ):
                                yr_p = p_norm.this_year
                                if _should_proxy_sub(yr_p):
                                    yr_res = _eval_intermediate_single(yr_p)
                                    if yr_res is not None:
                                        if sub_is_stock or sub_is_enum:
                                            return yr_res
                                        return (
                                            np.asarray(yr_res, dtype=sub_dtype) / 12.0
                                        )
                            elif is_inter_stock_annual:
                                last_m = p_norm.get_subperiods(pe_periods.MONTH)[-1]
                                if _should_proxy_sub(last_m):
                                    one_last = _eval_intermediate_single(last_m)
                                    if one_last is not None:
                                        return (
                                            one_last
                                            if sub_is_enum
                                            else np.asarray(one_last, dtype=sub_dtype)
                                        )
                            elif is_inter_flow_annual:
                                acc_dtype = np.int64 if sub_dtype is bool else sub_dtype
                                m_tot = np.zeros(person.count, dtype=acc_dtype)
                                any_reformed = False
                                for m_cur in p_norm.get_subperiods(pe_periods.MONTH):
                                    if _should_proxy_sub(m_cur):
                                        one_res = _eval_intermediate_single(m_cur)
                                        if one_res is not None:
                                            any_reformed = True
                                            m_tot = m_tot + np.asarray(
                                                one_res, dtype=sub_dtype
                                            ).astype(acc_dtype)
                                        else:
                                            m_tot = m_tot + np.asarray(
                                                self._wrapped(variable_name, m_cur),
                                                dtype=sub_dtype,
                                            ).astype(acc_dtype)
                                    else:
                                        m_tot = m_tot + np.asarray(
                                            self._wrapped(variable_name, m_cur),
                                            dtype=sub_dtype,
                                        ).astype(acc_dtype)
                                if any_reformed:
                                    return m_tot
                if options is None and not a_req and not kw_req:
                    return self._wrapped(variable_name, period)
                return self._wrapped(variable_name, period, options, *a_req, **kw_req)

        return _SparseAwareEntity(ent_obj)

    def _eval_adds_subtracts_for_var(target_v, p_eval, _visiting=frozenset()):
        # Match Core's add/subtract arithmetic: scalar parameters accumulate as
        # Python float64 (e.g. 4096.20 - 1114.20 == 2982.00) while float32
        # variable arrays retain native float32 arithmetic before final float32 cast.
        from policyengine_core.parameters import get_parameter

        acc = 0
        t_vname = getattr(target_v, "name", var_name)

        def _resolve_term(term_name):
            if term_name in tbs.variables:
                if called_vars is not None:
                    called_vars.add(term_name)
                if term_name != t_vname and term_name in _SPARSE_SIBLINGS:
                    sub_res = eval_reformed_sparse_var_core(
                        person,
                        p_eval,
                        parameters,
                        term_name,
                        branch_name=branch_name,
                        nonnegative=False,
                    )
                    if sub_res is not None:
                        return sub_res.astype(np.float32)
                if (
                    term_name != t_vname
                    and term_name not in _visiting
                    and tbs.variables[term_name].entity.key == target_v.entity.key
                ):
                    proxy_t = _make_sparse_proxy(
                        person, _visiting=_visiting | {t_vname}
                    )
                    return np.asarray(proxy_t(term_name, p_eval), dtype=np.float32)
                return np.asarray(
                    sim.calculate(term_name, p_eval, map_to=target_v.entity.key),
                    dtype=np.float32,
                )
            return float(get_parameter(tbs.parameters, str(term_name))(p_eval))

        def _expand_terms(spec):
            if not spec:
                return []
            if isinstance(spec, str):
                return list(get_parameter(tbs.parameters, spec)(p_eval))
            return list(spec)

        for t_add in _expand_terms(getattr(target_v, "adds", None)):
            acc = acc + _resolve_term(t_add)
        for t_sub in _expand_terms(getattr(target_v, "subtracts", None)):
            acc = acc - _resolve_term(t_sub)
        return (
            np.broadcast_to(np.asarray(acc, dtype=np.float32), (person.count,))
            .astype(np.float64)
            .copy()
        )

    def _eval_adds_subtracts_f32():
        return _eval_adds_subtracts_for_var(vr, target_period)

    def _ltss_uprating_index_value(u_param, instant):
        try:
            val = u_param(instant)
            if val is not None:
                return float(val)
        except Exception:
            pass
        defined = [
            vai for vai in getattr(u_param, "values_list", []) if vai.value is not None
        ]
        if not defined:
            return None
        instant_str = str(instant)
        for vai in defined:
            if vai.instant_str <= instant_str:
                return float(vai.value)
        return float(defined[-1].value)

    def _eval_input_only_carryover(holder_obj):
        out_c = np.full(person.count, default_val, dtype=np.float64)
        upr_spec_c = getattr(vr, "uprating", None)
        can_auto_carry = getattr(tbs, "auto_carry_over_input_variables", False) and (
            getattr(vr, "calculate_output", None) is None
        )
        if holder_obj is None or (upr_spec_c is None and not can_auto_carry):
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
            if not can_auto_carry and (
                u_param_c is None or pp.unit != target_period.unit
            ):
                continue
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
                u_src = _ltss_uprating_index_value(u_param_c, pp.start)
                u_tgt = _ltss_uprating_index_value(u_param_c, target_period.start)
                if u_src is not None and u_tgt is not None and u_src != 0.0:
                    p64 = p64 * (u_tgt / u_src)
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
                    if raw_v is None:
                        fn_vals = np.full(person.count, default_val, dtype=np.float64)
                    else:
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
                if sib_mixed or (called_vars is not None and not direct_in):
                    break
        if sib_mixed or (called_vars is not None and not direct_in):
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
                        if raw_v is None:
                            out = np.full(person.count, default_val, dtype=np.float64)
                        else:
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
            if getattr(vr, "is_neutralized", False) or getattr(vr, "is_deleted", False):
                out = np.full(person.count, default_val, dtype=np.float64)
            else:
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
            try:
                ab = tax_benefit_system.parameters(period_obj).gov.abolitions
                if var_name in ab and bool(ab[var_name]):
                    return True
            except Exception:
                pass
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
                    ax_name in PRECISION_RESIDUAL_MAP
                    or ax_name in _ALL_MARKER_MAP
                    or ax_name
                    in (
                        MN_EXPENSES_VAR,
                        STUDENT_REG_VAR,
                        PRIOR_ELIG_VAR,
                        AGE_VAR,
                        BIRTH_YEAR_VAR,
                        ABD_VAR,
                    )
                    or (isinstance(ax_name, str) and "medicaid_ltss" in ax_name)
                ):
                    has_relevant_axis = True
    relevant_keys = (
        set(PRECISION_RESIDUAL_MAP)
        | set(CARRY_FORWARD_MONTHLY_VARS)
        | set(DIRECT_GROSS_OVERRIDE_MAP)
        | set(_ALL_MARKER_MAP)
        | {
            COUNTABLE_INCOME_VAR,
            MN_EXPENSES_VAR,
            STUDENT_REG_VAR,
            PRIOR_ELIG_VAR,
            AGE_VAR,
            BIRTH_YEAR_VAR,
            ABD_VAR,
        }
    )
    needs_copy = has_relevant_axis
    if not needs_copy:
        for p_data in people.values():
            if isinstance(p_data, dict) and any(
                k in relevant_keys or (isinstance(k, str) and "medicaid_ltss" in k)
                for k in p_data
            ):
                needs_copy = True
                break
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
    #    BEFORE sparse redirection pops/rewrites COUNTABLE_INCOME/GROSS_U/GROSS_E/CSRA,
    #    and redirect 2026+ unreformed CSRA inputs/axes into CSRA_OVERRIDE_VAR.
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
                for _src_ov_v, _dst_ov_v in (
                    (
                        INDIVIDUAL_COUNTABLE_INCOME_VAR,
                        INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
                    ),
                    (MMMNA_VAR, MMMNA_OVERRIDE_VAR),
                ):
                    if (
                        ax_n == _src_ov_v
                        and _is_2026_or_later(str(ax_p))
                        and not _is_var_reformed(
                            tax_benefit_system, _src_ov_v, period_obj=ax_p
                        )
                    ):
                        ax["name"] = _dst_ov_v
                        break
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
        for _src_ov_v, _dst_ov_v in (
            (
                INDIVIDUAL_COUNTABLE_INCOME_VAR,
                INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
            ),
            (MMMNA_VAR, MMMNA_OVERRIDE_VAR),
        ):
            if _src_ov_v in p_data_b9:
                raw_csra = p_data_b9[_src_ov_v]
                if isinstance(raw_csra, dict):
                    keep_c = {}
                    raw_dst_c = p_data_b9.get(_dst_ov_v)
                    move_c = (
                        {mk: mv for mk, mv in raw_dst_c.items() if mv is not None}
                        if isinstance(raw_dst_c, dict)
                        else (
                            {str(default_period): raw_dst_c}
                            if raw_dst_c is not None and default_period is not None
                            else {}
                        )
                    )
                    move_c_canon = {_canon_period_str(mk) for mk in move_c}
                    moved_c = False
                    for pk_c, vk_c in raw_csra.items():
                        if vk_c is None:
                            keep_c[pk_c] = vk_c
                        elif _is_2026_or_later(str(pk_c)) and not _is_var_reformed(
                            tax_benefit_system, _src_ov_v, period_obj=pk_c
                        ):
                            ck_c = _canon_period_str(pk_c)
                            if ck_c not in move_c_canon:
                                move_c[ck_c] = vk_c
                                move_c_canon.add(ck_c)
                            moved_c = True
                        else:
                            keep_c[pk_c] = vk_c
                    if moved_c:
                        if keep_c:
                            p_data_b9[_src_ov_v] = keep_c
                        else:
                            p_data_b9.pop(_src_ov_v, None)
                        p_data_b9[_dst_ov_v] = move_c
                elif (
                    raw_csra is not None
                    and _is_2026_or_later(str(default_period))
                    and not _is_var_reformed(
                        tax_benefit_system, _src_ov_v, period_obj=default_period
                    )
                ):
                    p_data_b9.pop(_src_ov_v, None)
                    cur_dst_c = p_data_b9.get(_dst_ov_v)
                    if cur_dst_c is None:
                        p_data_b9[_dst_ov_v] = raw_csra
                    elif isinstance(cur_dst_c, dict) and default_period is not None:
                        clean_dst = {
                            mk: mv for mk, mv in cur_dst_c.items() if mv is not None
                        }
                        ck_def = _canon_period_str(default_period)
                        if ck_def not in {_canon_period_str(mk) for mk in clean_dst}:
                            clean_dst[ck_def] = raw_csra
                        p_data_b9[_dst_ov_v] = clean_dst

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
                    if p_data.get(COUNTABLE_INCOME_OVERRIDE_VAR) is None:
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
                ex_gov = p_data.get(gross_ov_var)
                ex_gov_keys = (
                    {
                        _canon_period_str(ek)
                        for ek, ev in ex_gov.items()
                        if ev is not None
                    }
                    if isinstance(ex_gov, dict)
                    else (
                        {_canon_period_str(default_period)}
                        if ex_gov is not None and default_period is not None
                        else set()
                    )
                )
                dropped_g = False
                for k, v in raw_val.items():
                    if v is None:
                        continue
                    ck = _canon_period_str(k)
                    if _is_reformed_at(gross_var, k):
                        kept_g[k] = v
                        sparse_reformed_supplied.setdefault((gross_var, ck), set()).add(
                            p_idx
                        )
                    elif ck in ex_gov_keys:
                        # Explicit companion override already governs ck; drop
                        # the direct gross entry so the formula reads ex_gov.
                        dropped_g = True
                    else:
                        redir_g[ck] = v
                if redir_g or dropped_g:
                    if kept_g:
                        p_data[gross_var] = kept_g
                    else:
                        p_data.pop(gross_var)
                    if redir_g:
                        _merge_redirected_into_ov(p_data, gross_ov_var, redir_g)
            elif raw_val is not None and not _is_reformed_at(gross_var, default_period):
                p_data.pop(gross_var)
                if p_data.get(gross_ov_var) is None:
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


def _invalidate_ltss_dependents(sim, period_obj, branch_name="default"):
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
        get_vis = getattr(sim, "_get_visible_branch_names", None)
        vis_branches = list(get_vis()) if callable(get_vis) else [branch_name]
        dep_holders = []
        for pop in getattr(sim, "populations", {}).values():
            holders = getattr(pop, "_holders", None)
            if not isinstance(holders, dict):
                continue
            for v_name, dep_h in list(holders.items()):
                if (
                    v_name.endswith("_precision_residual")
                    or v_name.endswith("_explicit_marker")
                    or v_name.endswith("_override")
                ):
                    continue
                dep_holders.append((v_name, dep_h))

        def _delete_exact_period_only(dep_h_obj, p_del_obj, vb_name, dep_inputs_set):
            # Never call Holder.delete_arrays or Storage.delete on a containing
            # period (e.g. a cached annual sum) that encloses genuine sub-period
            # user inputs (monthly reports), because Core's delete() uses
            # period.contains(...) and sweeps all contained periods.
            contains_input = any(
                getattr(p_del_obj, "start", None) is not None
                and getattr(p_del_obj, "stop", None) is not None
                and getattr(inp_p, "start", None) is not None
                and getattr(inp_p, "stop", None) is not None
                and p_del_obj.start <= inp_p.start
                and inp_p.stop <= p_del_obj.stop
                for inp_p in dep_inputs_set
            )
            disk_st = getattr(dep_h_obj, "_disk_storage", None)
            if not contains_input and (disk_st is None or hasattr(disk_st, "delete")):
                dep_h_obj.delete_arrays(p_del_obj, branch_name=vb_name)
                return
            exact_key = f"{vb_name}:{p_del_obj}"
            mem = getattr(dep_h_obj, "_memory_storage", None)
            if mem is not None and isinstance(getattr(mem, "_arrays", None), dict):
                if exact_key in mem._arrays:
                    mem._arrays.pop(exact_key, None)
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
            for vb in vis_branches:
                dep_inputs = set(dep_h.get_input_periods(branch_name=vb))
                if period_obj is None:
                    if not dep_inputs:
                        dep_h.delete_arrays(None, branch_name=vb)
                        _evict_fast_cache(sim, dep)
                        continue
                    periods_to_clear = set(_holder_known_periods(dep_h, vb))
                    fc = getattr(sim, "_fast_cache", None)
                    if isinstance(fc, dict):
                        for k in list(fc.keys()):
                            if isinstance(k, tuple) and len(k) >= 2 and k[0] == dep:
                                if k[1] not in dep_inputs:
                                    fc.pop(k, None)
                    for p_del in periods_to_clear:
                        if p_del not in dep_inputs:
                            _delete_exact_period_only(dep_h, p_del, vb, dep_inputs)
                            _evict_fast_cache(sim, dep, p_del)
                    continue
                periods_to_clear = set(explicit_periods)
                for stored_p in _holder_known_periods(dep_h, vb):
                    if min_start is None or getattr(stored_p, "start", None) is None:
                        periods_to_clear.add(stored_p)
                    elif stored_p.start >= min_start:
                        periods_to_clear.add(stored_p)
                fc = getattr(sim, "_fast_cache", None)
                if isinstance(fc, dict):
                    for k in list(fc.keys()):
                        if isinstance(k, tuple) and len(k) >= 2 and k[0] == dep:
                            kp = k[1]
                            if (
                                kp in periods_to_clear
                                or min_start is None
                                or (
                                    getattr(kp, "start", None) is not None
                                    and kp.start >= min_start
                                )
                            ):
                                if kp not in dep_inputs:
                                    fc.pop(k, None)
                for p_del in periods_to_clear:
                    if p_del not in dep_inputs:
                        _delete_exact_period_only(dep_h, p_del, vb, dep_inputs)
                        _evict_fast_cache(sim, dep, p_del)
    finally:
        _IN_INVALIDATION.reset(inv_tok)


def install_ltss_mn_input_hooks():
    """Capture exact float64 residuals (inputs & N-point axes) and invalidate caches."""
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
                    sim._ltss_input_dict = raw_ent_in
                    try:
                        p_ent = raw_ent_in.get("people") or raw_ent_in.get("persons")
                        if isinstance(p_ent, dict):
                            sim._ltss_builder_people_order = tuple(p_ent.keys())
                            ssdi_map = {
                                pid: dict(pdata["social_security_disability"])
                                for pid, pdata in p_ent.items()
                                if isinstance(pdata, dict)
                                and isinstance(
                                    pdata.get("social_security_disability"), dict
                                )
                            }
                            if ssdi_map:
                                sim._ltss_builder_ssdi_input = ssdi_map
                            ssdi_rep_map = {
                                pid: dict(pdata["social_security_disability_reported"])
                                for pid, pdata in p_ent.items()
                                if isinstance(pdata, dict)
                                and isinstance(
                                    pdata.get("social_security_disability_reported"),
                                    dict,
                                )
                            }
                            if ssdi_rep_map:
                                sim._ltss_builder_ssdi_reported_input = ssdi_rep_map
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
                                sim._ltss_builder_monthly_age_input = ma_map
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
                                sim._ltss_builder_ind_res_input = ind_res_map
                    except Exception:
                        pass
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
                    src_arr = self.get_input(ax_name, ax_p)
                    if src_arr is not None and src_arr.size >= total_cells * step:
                        stored64 = np.asarray(
                            src_arr[ax_idx::step], dtype=np.float32
                        ).astype(np.float64)
                    else:
                        stored64 = vals64.astype(np.float32).astype(np.float64)
                    res_vals = (vals64 - stored64).astype(np.float32)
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

    raw_delete_arrays_orig = Holder.delete_arrays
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

    @wraps(set_input)
    def set_input_with_ltss_precision(holder, period, array, branch_name="default"):
        var_name = holder.variable.name
        res_name = PRECISION_RESIDUAL_MAP.get(var_name)
        residual = None
        arr64 = None
        sim = getattr(holder, "simulation", None)
        post_build = not _IN_BUILDER_LOAD.get() and not holder.variable.is_neutralized
        if (
            post_build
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
        is_noop_write = False
        norm_scalar_arr = None
        if sim is not None and post_build and not _IN_INVALIDATION.get():
            try:
                p_norm_np = (
                    period
                    if isinstance(period, pe_periods.Period)
                    else pe_periods.period(period)
                )
                if p_norm_np in holder.get_input_periods(branch_name=branch_name):
                    prev_arr_np = holder.get_array(p_norm_np, branch_name=branch_name)
                    if prev_arr_np is not None:
                        prev_np = np.asarray(prev_arr_np)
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
        if res_name is not None and post_build:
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
        # Batch 13 R9 P1 #1: Setting a January monthly override on annual
        # social_security_disability when a calendar-year input already exists
        # collides with Core's rolling-year storage slot ("year:YYYY-01:1" ==
        # "YYYY") and raises ValueError: Inconsistent input. Preserve the
        # existing annual input and record the January override directly in
        # _ltss_ssdi_exact_inputs without touching Core's colliding annual slot.
        _p_jan_ssdi = (
            None
            if None is not None
            else (
                pe_periods.period(period)
                if var_name == "social_security_disability"
                else None
            )
        )
        _p_mo_ssdi = (
            None
            if None is not None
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
            and post_build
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
                    _ss_set_mo = getattr(sim, "_ltss_ss_set_inputs", frozenset())
                    if not isinstance(_ss_set_mo, frozenset):
                        _ss_set_mo = frozenset(_ss_set_mo)
                    sim._ltss_ss_set_inputs = _ss_set_mo | {
                        (branch_name, var_name, _p_mo_ssdi)
                    }
                    _tok_ss_i = _IN_INVALIDATION.set(True)
                    try:
                        _invalidate_ltss_dependents(sim, None, branch_name=branch_name)
                    finally:
                        _IN_INVALIDATION.reset(_tok_ss_i)
                    _fc_mo = getattr(sim, "_fast_cache", None)
                    if isinstance(_fc_mo, dict):
                        _fc_mo.clear()
                return result_mo
        call_array = norm_scalar_arr if norm_scalar_arr is not None else array
        result = set_input(holder, period, call_array, branch_name)
        # Record runtime post-build set_input periods on the holder itself so
        # variables like `is_child_of_tax_head` and `monthly_age` distinguish
        # runtime whole-vector writes from sparse constructor inputs (Batch 13 R21 P1 #3).
        if (
            post_build
            and not _IN_BUILDER_LOAD.get()
            and sim is not None
            and not getattr(getattr(holder, "variable", None), "is_neutralized", False)
        ):
            try:
                _p_rt_rec = pe_periods.period(period)
            except Exception:
                _p_rt_rec = None
            if _p_rt_rec is not None:
                _h_rec = getattr(holder, "_ltss_set_inputs", None)
                holder._ltss_set_inputs = (
                    frozenset(_h_rec) if _h_rec is not None else frozenset()
                ) | {(branch_name, _p_rt_rec)}
            if var_name == "is_child_of_tax_head":
                _tok_ic_i = _IN_INVALIDATION.set(True)
                try:
                    _invalidate_ltss_dependents(sim, None, branch_name=branch_name)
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
            and post_build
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
            and post_build
            and not _IN_BUILDER_LOAD.get()
            and sim is not None
        ):
            try:
                _p_ind_rec = pe_periods.period(period)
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
        if is_noop_write and sim is not None and post_build:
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
                        prev_mk_np = mk_h_np.get_array(p_mk_np, branch_name=branch_name)
                        if prev_mk_np is None or not bool(
                            np.all(np.asarray(prev_mk_np, dtype=bool))
                        ):
                            is_noop_write = False
                except Exception:
                    is_noop_write = False
        if is_noop_write and sim is not None and post_build:
            ov_nm_np = SPARSE_OVERRIDE_MAP.get(var_name)
            if (
                ov_nm_np is not None
                and ov_nm_np in sim.tax_benefit_system.variables
                and not _is_var_reformed(
                    sim.tax_benefit_system, var_name, period_obj=p_norm_np
                )
            ):
                try:
                    ov_h_np = sim.get_holder(ov_nm_np)
                    if not ov_h_np.variable.is_neutralized:
                        prev_ov_np = ov_h_np.get_array(
                            p_norm_np, branch_name=branch_name
                        )
                        if prev_ov_np is None:
                            is_noop_write = False
                        else:
                            new_ov_np = np.asarray(call_array, dtype=np.float32)
                            if new_ov_np.ndim == 0 and np.asarray(prev_ov_np).ndim > 0:
                                new_ov_np = np.broadcast_to(
                                    new_ov_np, np.asarray(prev_ov_np).shape
                                )
                            if not np.array_equal(
                                np.asarray(prev_ov_np), new_ov_np, equal_nan=True
                            ):
                                is_noop_write = False
                except Exception:
                    is_noop_write = False
        if is_noop_write and var_name != "medicaid_ltss_is_hospital_inpatient":
            if (
                res_name is not None
                and residual is not None
                and sim is not None
                and post_build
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
                        prev_r = rh_np.get_array(p_n, branch_name=branch_name)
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
                src_var_nm = getattr(
                    getattr(src_holder, "variable", None), "name", None
                )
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
                if not isinstance(rec_wy, set):
                    rec_wy = set()
                    holder._ltss_set_inputs = rec_wy
                rec_wy.add((branch_name, period_obj))
            if var_name == "medicaid_ltss_setting":
                rec_s = getattr(holder, "_ltss_set_inputs", None)
                if not isinstance(rec_s, set):
                    rec_s = set()
                    holder._ltss_set_inputs = rec_s
                rec_s.add((branch_name, period_obj))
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

            def _explicit_companion_ov_mask(ov_nm_chk):
                n_p_ov = sim.populations["person"].count
                mask = np.zeros(n_p_ov, dtype=bool)
                ov_h_chk = sim.get_holder(ov_nm_chk)
                if period_obj not in set(
                    ov_h_chk.get_input_periods(branch_name=branch_name)
                ):
                    return mask
                _exp_masks = getattr(
                    sim, "_ltss_explicit_companion_override_masks", None
                )
                if isinstance(_exp_masks, dict):
                    _m_b = _exp_masks.get((ov_nm_chk, period_obj, branch_name))
                    if _m_b is not None and len(_m_b) == n_p_ov:
                        mask |= np.asarray(_m_b, dtype=bool)
                _sit_in = getattr(sim, "situation_input", None) or getattr(
                    sim, "_ltss_builder_input", None
                )
                _ppl_in = _sit_in.get("people") if isinstance(_sit_in, dict) else None
                if isinstance(_ppl_in, dict):
                    _def_p_raw = getattr(sim, "default_input_period", None) or getattr(
                        sim, "default_period", None
                    )
                    for _p_i, _pd in enumerate(_ppl_in.values()):
                        if _p_i >= n_p_ov or not isinstance(_pd, dict):
                            continue
                        if ov_nm_chk not in _pd:
                            continue
                        _ov_v = _pd[ov_nm_chk]
                        if isinstance(_ov_v, dict):
                            for _ok, _ov_val in _ov_v.items():
                                if _ov_val is None:
                                    continue
                                try:
                                    if pe_periods.period(str(_ok)) == period_obj:
                                        mask[_p_i] = True
                                        break
                                except Exception:
                                    pass
                        elif _ov_v is not None and _def_p_raw is not None:
                            try:
                                if pe_periods.period(str(_def_p_raw)) == period_obj:
                                    mask[_p_i] = True
                            except Exception:
                                pass
                return mask

            if var_name in (
                COUNTABLE_INCOME_OVERRIDE_VAR,
                GROSS_U_OVERRIDE_VAR,
                GROSS_E_OVERRIDE_VAR,
                CSRA_OVERRIDE_VAR,
                INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
                MMMNA_OVERRIDE_VAR,
            ):
                _exp_masks = getattr(
                    sim, "_ltss_explicit_companion_override_masks", None
                )
                if not isinstance(_exp_masks, dict):
                    _exp_masks = {}
                    sim._ltss_explicit_companion_override_masks = _exp_masks
                _n_p_ov_set = sim.populations["person"].count
                if arr64 is not None:
                    _ov_active_m = np.asarray(arr64, dtype=np.float64) >= 0.0
                    if _ov_active_m.ndim == 0:
                        _ov_active_m = np.full(
                            _n_p_ov_set, bool(_ov_active_m), dtype=bool
                        )
                    elif len(_ov_active_m) != _n_p_ov_set:
                        _ov_active_m = np.ones(_n_p_ov_set, dtype=bool)
                else:
                    try:
                        _ov_a_raw = np.asarray(call_array, dtype=np.float64)
                        _ov_active_m = _ov_a_raw >= 0.0
                        if _ov_active_m.ndim == 0:
                            _ov_active_m = np.full(
                                _n_p_ov_set, bool(_ov_active_m), dtype=bool
                            )
                        elif len(_ov_active_m) != _n_p_ov_set:
                            _ov_active_m = np.ones(_n_p_ov_set, dtype=bool)
                    except Exception:
                        _ov_active_m = np.ones(_n_p_ov_set, dtype=bool)
                _exp_masks[(var_name, period_obj, branch_name)] = _ov_active_m

            def _reg_sim_in(v_nm):
                iv = getattr(sim, "input_variables", None)
                if isinstance(iv, (set, list)):
                    if getattr(sim, "_ltss_own_input_vars_id", None) != id(sim):
                        iv = type(iv)(iv)
                        sim.input_variables = iv
                        sim._ltss_own_input_vars_id = id(sim)
                    if isinstance(iv, set):
                        iv.add(v_nm)
                    elif v_nm not in iv:
                        iv.append(v_nm)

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
            if (
                var_name == COUNTABLE_INCOME_VAR
                and arr64 is not None
                and _is_2026_or_later(str(period_obj))
                and not _is_var_reformed(
                    sim.tax_benefit_system, COUNTABLE_INCOME_VAR, period_obj=period_obj
                )
                and COUNTABLE_INCOME_OVERRIDE_VAR in sim.tax_benefit_system.variables
            ):
                _ci_exp_mask = _explicit_companion_ov_mask(
                    COUNTABLE_INCOME_OVERRIDE_VAR
                )
                if not np.all(_ci_exp_mask):
                    ov_holder = sim.get_holder(COUNTABLE_INCOME_OVERRIDE_VAR)
                    if not ov_holder.variable.is_neutralized:
                        new_ov_f32 = arr64.astype(np.float32)
                        if np.any(_ci_exp_mask):
                            cur_ov_arr = ov_holder.get_array(
                                period_obj, branch_name=branch_name
                            )
                            if cur_ov_arr is None:
                                cur_ov_f32 = np.full(
                                    len(_ci_exp_mask),
                                    ov_holder.variable.default_value,
                                    dtype=np.float32,
                                )
                            else:
                                cur_ov_f32 = np.asarray(cur_ov_arr, dtype=np.float32)
                            new_ov_f32 = np.where(_ci_exp_mask, cur_ov_f32, new_ov_f32)
                        set_input(
                            ov_holder,
                            period,
                            new_ov_f32,
                            branch_name,
                        )
                        _reg_sim_in(COUNTABLE_INCOME_OVERRIDE_VAR)
                        ov_res_name = PRECISION_RESIDUAL_MAP.get(
                            COUNTABLE_INCOME_OVERRIDE_VAR
                        )
                        if (
                            residual is not None
                            and ov_res_name in sim.tax_benefit_system.variables
                        ):
                            ov_res_h = sim.get_holder(ov_res_name)
                            if not ov_res_h.variable.is_neutralized:
                                new_res = residual
                                if np.any(_ci_exp_mask):
                                    cur_res_arr = ov_res_h.get_array(
                                        period_obj, branch_name=branch_name
                                    )
                                    cur_res_f32 = (
                                        np.asarray(cur_res_arr, dtype=np.float32)
                                        if cur_res_arr is not None
                                        else np.zeros(
                                            len(_ci_exp_mask), dtype=np.float32
                                        )
                                    )
                                    new_res = np.where(
                                        _ci_exp_mask, cur_res_f32, residual
                                    )
                                set_input(ov_res_h, period, new_res, branch_name)
                                _reg_sim_in(ov_res_name)
            if (
                var_name in DIRECT_GROSS_OVERRIDE_MAP
                and arr64 is not None
                and not _is_var_reformed(
                    sim.tax_benefit_system, var_name, period_obj=period_obj
                )
            ):
                gross_ov_var = DIRECT_GROSS_OVERRIDE_MAP[var_name]
                if gross_ov_var in sim.tax_benefit_system.variables:
                    _g_exp_mask = _explicit_companion_ov_mask(gross_ov_var)
                    if not np.all(_g_exp_mask):
                        gov_holder = sim.get_holder(gross_ov_var)
                        if not gov_holder.variable.is_neutralized:
                            new_gov_f32 = arr64.astype(np.float32)
                            if np.any(_g_exp_mask):
                                cur_gov_arr = gov_holder.get_array(
                                    period_obj, branch_name=branch_name
                                )
                                cur_gov_f32 = (
                                    np.asarray(cur_gov_arr, dtype=np.float32)
                                    if cur_gov_arr is not None
                                    else np.full(
                                        len(_g_exp_mask),
                                        gov_holder.variable.default_value,
                                        dtype=np.float32,
                                    )
                                )
                                new_gov_f32 = np.where(
                                    _g_exp_mask, cur_gov_f32, new_gov_f32
                                )
                            set_input(
                                gov_holder,
                                period,
                                new_gov_f32,
                                branch_name,
                            )
                            _reg_sim_in(gross_ov_var)
                            gov_res_name = PRECISION_RESIDUAL_MAP.get(gross_ov_var)
                            if (
                                residual is not None
                                and gov_res_name in sim.tax_benefit_system.variables
                            ):
                                gov_res_h = sim.get_holder(gov_res_name)
                                if not gov_res_h.variable.is_neutralized:
                                    new_gres = residual
                                    if np.any(_g_exp_mask):
                                        cur_gres_arr = gov_res_h.get_array(
                                            period_obj, branch_name=branch_name
                                        )
                                        cur_gres_f32 = (
                                            np.asarray(cur_gres_arr, dtype=np.float32)
                                            if cur_gres_arr is not None
                                            else np.zeros(
                                                len(_g_exp_mask), dtype=np.float32
                                            )
                                        )
                                        new_gres = np.where(
                                            _g_exp_mask, cur_gres_f32, residual
                                        )
                                    set_input(gov_res_h, period, new_gres, branch_name)
                                    _reg_sim_in(gov_res_name)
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
                    _reg_sim_in(_ALL_MARKER_MAP[var_name])
                    if _ALL_MARKER_MAP[var_name] == SS_MARKER_VAR:
                        p_ss_rec = (
                            pe_periods.period(p_mk_b9)
                            if not isinstance(p_mk_b9, pe_periods.Period)
                            else p_mk_b9
                        )
                        ss_set_prev = getattr(sim, "_ltss_ss_set_inputs", frozenset())
                        if not isinstance(ss_set_prev, frozenset):
                            ss_set_prev = frozenset(ss_set_prev)
                        sim._ltss_ss_set_inputs = ss_set_prev | {
                            (branch_name, var_name, p_ss_rec)
                        }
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
                                    p_orig_ssdi = pe_periods.period(period)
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
                        ss_del_prev = getattr(
                            sim, "_ltss_ss_deleted_inputs", frozenset()
                        )
                        if ss_del_prev:
                            sim._ltss_ss_deleted_inputs = frozenset(
                                item
                                for item in ss_del_prev
                                if not (
                                    item[0] == branch_name
                                    and item[1] == var_name
                                    and (item[2] is None or item[2] == p_ss_rec)
                                )
                            )
            for _src_si_v, _dst_si_v in (
                (
                    INDIVIDUAL_COUNTABLE_INCOME_VAR,
                    INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
                ),
                (MMMNA_VAR, MMMNA_OVERRIDE_VAR),
            ):
                if (
                    var_name == _src_si_v
                    and arr64 is not None
                    and not _is_var_reformed(
                        sim.tax_benefit_system, _src_si_v, period_obj=period_obj
                    )
                    and _dst_si_v in sim.tax_benefit_system.variables
                ):
                    csra_ov_h = sim.get_holder(_dst_si_v)
                    if not csra_ov_h.variable.is_neutralized:
                        set_input(
                            csra_ov_h,
                            period,
                            arr64.astype(np.float32),
                            branch_name,
                        )
                        _register_sim_input_var(sim, _dst_si_v)
                        _dst_res_v = PRECISION_RESIDUAL_MAP.get(_dst_si_v)
                        if (
                            residual is not None
                            and _dst_res_v is not None
                            and _dst_res_v != res_name
                            and _dst_res_v in sim.tax_benefit_system.variables
                        ):
                            _dst_res_h = sim.get_holder(_dst_res_v)
                            if not _dst_res_h.variable.is_neutralized:
                                set_input(_dst_res_h, period, residual, branch_name)
                                _register_sim_input_var(sim, _dst_res_v)
            if _should_invalidate_ltss(var_name, sim):
                _invalidate_ltss_dependents(sim, period_obj, branch_name=branch_name)
        return result

    set_input_with_ltss_precision._captures_ltss_mn_precision = True
    Holder.set_input = set_input_with_ltss_precision

    orig_put_in_cache = Holder.put_in_cache
    if not getattr(orig_put_in_cache, "_tracks_ltss_derived_cache", False):

        @wraps(orig_put_in_cache)
        def put_in_cache_tracking_ltss(
            holder, value, period, branch_name="default", derived=False
        ):
            if derived and "medicaid_ltss" in holder.variable.name:
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    sim._ltss_ever_computed = True
                    if getattr(Holder, "_set", None) is None:
                        sim._ltss_derived_cache_epoch = (
                            getattr(sim, "_ltss_derived_cache_epoch", 0) + 1
                        )
            return orig_put_in_cache(
                holder, value, period, branch_name=branch_name, derived=derived
            )

        put_in_cache_tracking_ltss._tracks_ltss_derived_cache = True
        Holder.put_in_cache = put_in_cache_tracking_ltss

    orig_holder_set = Holder._set
    if not getattr(orig_holder_set, "_tracks_ltss_derived_cache", False):

        @wraps(orig_holder_set)
        def holder_set_tracking_ltss(holder, *args, **kwargs):
            derived = kwargs.get("derived", False)
            if not derived and len(args) >= 5:
                derived = bool(args[4])
            elif not derived and len(args) >= 4:
                derived = bool(args[3])
            if derived and "medicaid_ltss" in holder.variable.name:
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    sim._ltss_ever_computed = True
                    sim._ltss_derived_cache_epoch = (
                        getattr(sim, "_ltss_derived_cache_epoch", 0) + 1
                    )
            return orig_holder_set(holder, *args, **kwargs)

        holder_set_tracking_ltss._tracks_ltss_derived_cache = True
        Holder._set = holder_set_tracking_ltss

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
            if (
                sim is not None
                and period is None
                and getattr(sim, "_ltss_in_perturbation_sweep", False)
            ):
                return res
            if (
                sim is not None
                and not _IN_BUILDER_LOAD.get()
                and not _IN_INVALIDATION.get()
            ):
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
                if var_name == COUNTABLE_INCOME_VAR:
                    companions.append(COUNTABLE_INCOME_OVERRIDE_VAR)
                    ov_rn = PRECISION_RESIDUAL_MAP.get(COUNTABLE_INCOME_OVERRIDE_VAR)
                    if ov_rn is not None:
                        companions.append(ov_rn)
                elif var_name in DIRECT_GROSS_OVERRIDE_MAP:
                    ov_gv = DIRECT_GROSS_OVERRIDE_MAP[var_name]
                    companions.append(ov_gv)
                    ov_grn = PRECISION_RESIDUAL_MAP.get(ov_gv)
                    if ov_grn is not None:
                        companions.append(ov_grn)
                elif var_name == MN_EXPENSES_VAR:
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
                if var_name == "medicaid_ltss_individual_countable_resources":
                    # Batch 13 R12 P1 #11: clear runtime resource-verification
                    # markers and record deleted period so constructor values
                    # cannot be replayed after deletion.
                    _ind_bn = (
                        target_bn
                        if target_bn is not None
                        else getattr(sim, "branch_name", "default")
                    )
                    _p_del_ind = (
                        pe_periods.period(period) if period is not None else None
                    )
                    _ind_rt_del = getattr(sim, "_ltss_ind_res_set_inputs", None)
                    if isinstance(_ind_rt_del, set):
                        if _p_del_ind is None:
                            _ind_rt_del.difference_update(
                                {it for it in _ind_rt_del if it[0] == _ind_bn}
                            )
                        else:
                            _ind_rt_del.discard((_ind_bn, _p_del_ind))
                    _ind_del_rec = getattr(sim, "_ltss_ind_res_deleted_periods", None)
                    if not isinstance(_ind_del_rec, set):
                        _ind_del_rec = set()
                        sim._ltss_ind_res_deleted_periods = _ind_del_rec
                    _ind_del_rec.add((_ind_bn, _p_del_ind))
                if var_name == CSRA_VAR:
                    companions.append(CSRA_OVERRIDE_VAR)
                elif var_name == INDIVIDUAL_COUNTABLE_INCOME_VAR:
                    companions.append(INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR)
                elif var_name == MMMNA_VAR:
                    companions.append(MMMNA_OVERRIDE_VAR)
                    _mmmna_orn = PRECISION_RESIDUAL_MAP.get(MMMNA_OVERRIDE_VAR)
                    if _mmmna_orn is not None:
                        companions.append(_mmmna_orn)
                if (
                    var_name in _ALL_MARKER_MAP
                    and _ALL_MARKER_MAP[var_name] not in companions
                ):
                    if _ALL_MARKER_MAP[var_name] == SS_MARKER_VAR:
                        bn = (
                            target_bn
                            if target_bn is not None
                            else getattr(sim, "branch_name", "default")
                        )
                        ss_set_prev = getattr(sim, "_ltss_ss_set_inputs", frozenset())
                        if not isinstance(ss_set_prev, frozenset):
                            ss_set_prev = frozenset(ss_set_prev)
                        p_del_norm = (
                            pe_periods.period(period) if period is not None else None
                        )
                        if p_del_norm is None:
                            ss_set_rec = frozenset(
                                item
                                for item in ss_set_prev
                                if not (item[0] == bn and item[1] == var_name)
                            )
                        else:
                            ss_set_rec = ss_set_prev - {(bn, var_name, p_del_norm)}
                        sim._ltss_ss_set_inputs = ss_set_rec
                        ss_del_prev = getattr(
                            sim, "_ltss_ss_deleted_inputs", frozenset()
                        )
                        if not isinstance(ss_del_prev, frozenset):
                            ss_del_prev = frozenset(ss_del_prev)
                        ss_del_rec = ss_del_prev | {(bn, var_name, p_del_norm)}
                        sim._ltss_ss_deleted_inputs = ss_del_rec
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
                                            isinstance(_ss_set_chk, (set, frozenset))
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
                                    orig_delete_arrays(
                                        holder, p_store_del, *args, **kwargs
                                    )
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
                                            isinstance(ss_set_rec, (set, frozenset))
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
                                                orig_delete_arrays(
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
                                    if (bn, _ss_v, p_mk) in ss_del_rec or (
                                        bn,
                                        _ss_v,
                                        None,
                                    ) in ss_del_rec:
                                        continue
                                    _oh = sim.get_holder(_ss_v)
                                    _has_bn = p_mk in (
                                        set(_oh.get_input_periods(branch_name=bn))
                                        & set(_oh.get_known_periods(branch_name=bn))
                                    )
                                    if not _has_bn and not _ss_v.endswith("_reported"):
                                        for _src_bn in (
                                            f"__social_security_source__{bn}",
                                            "__social_security_source__",
                                        ):
                                            if p_mk in (
                                                set(
                                                    _oh.get_input_periods(
                                                        branch_name=_src_bn
                                                    )
                                                )
                                                & set(
                                                    _oh.get_known_periods(
                                                        branch_name=_src_bn
                                                    )
                                                )
                                            ):
                                                _has_bn = True
                                                break
                                    if not _has_bn:
                                        continue
                                    if (bn, _ss_v, p_mk) in ss_set_rec:
                                        surv[:] = True
                                        continue
                                    if len(pids) == n_p and sit_p:
                                        row_hit = np.zeros(n_p, dtype=bool)
                                        any_hit = False
                                        _cand_keys = [_ss_v]
                                        if _ss_v.endswith("_reported"):
                                            _base_ss = _ss_v[: -len("_reported")]
                                            if (
                                                bn,
                                                _base_ss,
                                                p_mk,
                                            ) not in ss_del_rec and (
                                                bn,
                                                _base_ss,
                                                None,
                                            ) not in ss_del_rec:
                                                _cand_keys.append(_base_ss)
                                        for idx_p, pid_p in enumerate(pids):
                                            pd = sit_p.get(pid_p)
                                            if not isinstance(pd, dict):
                                                continue
                                            for _ck in _cand_keys:
                                                v_raw = pd.get(_ck)
                                                if v_raw is None:
                                                    continue
                                                if isinstance(v_raw, dict):
                                                    for k_p, v_p in v_raw.items():
                                                        if v_p is None:
                                                            continue
                                                        try:
                                                            pk = pe_periods.period(
                                                                str(k_p)
                                                            )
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
                                                if row_hit[idx_p]:
                                                    break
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
                                        orig_delete_arrays(
                                            ss_mk_h, p_mk, branch_name=bn
                                        )
                                finally:
                                    _IN_INVALIDATION.reset(tok_ss)
                    else:
                        companions.append(_ALL_MARKER_MAP[var_name])
                if var_name in (
                    COUNTABLE_INCOME_OVERRIDE_VAR,
                    GROSS_U_OVERRIDE_VAR,
                    GROSS_E_OVERRIDE_VAR,
                    CSRA_OVERRIDE_VAR,
                    INDIVIDUAL_COUNTABLE_INCOME_OVERRIDE_VAR,
                    MMMNA_OVERRIDE_VAR,
                ) and isinstance(
                    getattr(sim, "_ltss_explicit_companion_override_masks", None),
                    dict,
                ):
                    _exp_m_del = sim._ltss_explicit_companion_override_masks
                    for _em_k in [
                        k
                        for k in list(_exp_m_del.keys())
                        if k[0] == var_name
                        and (target_bn is None or k[2] == target_bn)
                        and (p_obj is None or _period_covered_by(k[1], p_obj))
                    ]:
                        _exp_m_del.pop(_em_k, None)
                inv_tok = _IN_INVALIDATION.set(True)
                try:
                    sim_bn = getattr(sim, "branch_name", "default")
                    eff_bn = target_bn if target_bn is not None else sim_bn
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
                        _invalidate_ltss_dependents(sim, p_obj, branch_name=eff_bn)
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
        for _si_v in (
            "medicaid_ltss_setting",
            "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
        ):
            if _si_v in src_sim.tax_benefit_system.variables:
                try:
                    src_sh = src_sim.get_holder(_si_v)
                    dst_sh = dst_sim.get_holder(_si_v)
                    src_rec = getattr(src_sh, "_ltss_set_inputs", None)
                    if isinstance(src_rec, (set, frozenset)) and dst_sh is not None:
                        dst_sh._ltss_set_inputs = set(src_rec)
                except Exception:
                    pass
        if (
            force
            and "is_ssi_aged_blind_disabled" in src_sim.tax_benefit_system.variables
        ):
            try:
                src_ah = src_sim.get_holder("is_ssi_aged_blind_disabled")
                dst_ah = dst_sim.get_holder("is_ssi_aged_blind_disabled")
                src_pb = getattr(src_ah, "_ltss_post_build_inputs", None)
                if isinstance(src_pb, set) and dst_ah is not None:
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
            if isinstance(src_ss_set, (set, frozenset)):
                cloned._ltss_ss_set_inputs = frozenset(src_ss_set)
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
                    if isinstance(a_ss_s, (set, frozenset)):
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
                    child._ltss_ss_set_inputs = frozenset(snap_ss_set)
                if snap_ind:
                    child._ltss_ind_res_set_inputs = snap_ind
                child._ltss_ssdi_fork_initialized = True
            return child

        get_branch_with_ltss_ssdi_snapshot._snapshots_ltss_ssdi_branch = True
        CoreSimulation.get_branch = get_branch_with_ltss_ssdi_snapshot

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
                try:
                    if variable.is_neutralized or bool(
                        self.tax_benefit_system.parameters(period).gov.abolitions[
                            variable.name
                        ]
                    ):
                        return result
                except Exception:
                    pass
                from policyengine_core.simulations.simulation import _formula_simulation

                population = self.get_variable_population(variable_name)
                holder_sr = population.get_holder(variable_name)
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
                    if np.all((~defined_mask) | exp_mask):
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
        ss_rt = getattr(sim, "_ltss_ss_set_inputs", None)
        if isinstance(ss_rt, set) and any(
            v == "social_security_disability"
            and (
                rp == p_in
                or (
                    rp.start <= period.start
                    and rp.stop >= period.stop
                    and not (rp.unit == pe_periods.YEAR and rp.start == year.start)
                )
            )
            for _b, v, rp in ss_rt
        ):
            return np.ones(n_p, dtype=bool)
        if any_key:
            return rmask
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
    ind_r = _b14_with_res64_helper(
        np.maximum(person("medicaid_ltss_individual_countable_resources", period), 0.0),
        person(
            "medicaid_ltss_individual_countable_resources_precision_residual", period
        ),
    )
    dir_r = _b14_with_res64_helper(
        np.maximum(person("medicaid_ltss_countable_resources", period), 0.0),
        person("medicaid_ltss_countable_resources_precision_residual", period),
    )
    n_p = person.count
    ind_row_exp = ind_r > 0.0
    if sim is not None:
        ir_rt = getattr(sim, "_ltss_ind_res_set_inputs", None)
        has_rt_ind = isinstance(ir_rt, set) and any(
            rp == period or (rp.start <= period.start and rp.stop >= period.stop)
            for _b, rp in ir_rt
        )
        ind_h = person.get_holder("medicaid_ltss_individual_countable_resources")
        ind_in_ps = (
            set(ind_h.get_input_periods(branch_name=bn)) if ind_h is not None else set()
        )
        if has_rt_ind:
            ind_row_exp[:] = True
        elif any(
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
                if not any_k:
                    ind_row_exp[:] = True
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

    ci_ov_raw = np.asarray(
        person("medicaid_ltss_countable_income_override", period), dtype=np.float32
    )
    ci_ov = _with_r(
        np.maximum(ci_ov_raw, 0.0),
        person("medicaid_ltss_countable_income_override_precision_residual", period),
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
    has_direct = (ci_ov_raw >= 0.0) | ci_dir_mk | ci_reformed
    eff_ci = np.where(ci_ov_raw >= 0.0, np.maximum(ci_ov, 0.0), ci_val)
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


def compute_il_same_room_budgets64(person, period, parameters, prior_used_res64=None):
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
    il_fed_excl64 = _b14_with_res64_helper(
        np.maximum(person("medicaid_ltss_excluded_non_income", period), 0.0),
        person("medicaid_ltss_excluded_non_income_precision_residual", period),
    )
    il_u64 = np.maximum(
        np.where(
            u_use_annual,
            u_ann_trunc,
            np.floor(np.maximum(u_direct, 0.0) + 1e-9),
        )
        - np.floor(il_fed_excl64 + 1e-9),
        0.0,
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
        np.maximum(il_ci_direct64, 0.0),
        il_raw_ind_cnt64,
    )
    il_ind_ex64 = np.maximum(
        il_ind_cnt64 - float(p_il.medically_needy.income_level), 0.0
    )
    il_cpl_gross_part = np.where(il_has_ci_direct, 0.0, il_u64 + il_net_e64)
    il_cpl_dir_part = np.where(il_has_ci_direct, np.maximum(il_ci_direct64, 0.0), 0.0)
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
    il_priv64 = _b14_with_res64_helper(
        person("il_medicaid_ltss_private_pay_facility_rate", period),
        person("il_medicaid_ltss_private_pay_facility_rate_precision_residual", period),
    )
    proj64 = np.where(is_hosp, 0.0, coc64)
    res_proj64 = np.where(is_hosp, 0.0, np.maximum(coc64, il_priv64))
    inc_fac64 = _b14_with_res64_helper(
        person("medicaid_ltss_incurred_facility_care_expenses", period),
        person(
            "medicaid_ltss_incurred_facility_care_expenses_precision_residual", period
        ),
    )
    fac64 = np.where(inc_fac64 > 0.0, inc_fac64, proj64)
    res_fac64 = np.where(inc_fac64 > 0.0, inc_fac64, res_proj64)
    mn_exp64 = _b14_with_res64_helper(
        person("medicaid_ltss_medically_needy_expenses", period),
        person("medicaid_ltss_medically_needy_expenses_precision_residual", period),
    )
    ind_off64 = fac64 + mn_exp64
    res_ind_off64 = res_fac64 + mn_exp64
    cpl_off64 = person.marital_unit.sum(fac64) + person.marital_unit.sum(mn_exp64)
    il_ind_inc_ok = np.round(il_ind_ex64, 6) <= np.round(ind_off64, 6)
    il_ind_rem64 = np.maximum(res_ind_off64 - il_ind_ex64, 0.0)
    ind_res64 = _b14_ind_res_row64(person, period, sim, bn)
    il_ind_res_lim = float(p_il.resources.individual)
    if prior_used_res64 is not None:
        prior_used64 = np.asarray(prior_used_res64, dtype=np.float64)
    elif sim is not None and np.any(il_is_couple):
        # Carry prior-month individual used-resource exclusions into same-room
        # budget selection (89 Ill. Adm. Code § 120.384(c)) so income and
        # resource screens choose the same individual vs couple living
        # arrangement in subsequent months before redetermination.
        prior_used64 = np.zeros(person.count, dtype=np.float64)
        il_redet_c = np.asarray(
            person("il_medicaid_ltss_is_redetermination_or_reapplication", period),
            dtype=bool,
        )
        act_c = il_is_couple & ~il_redet_c
        if np.any(act_c):
            prior_ms = []
            for k_b in range(1, 12):
                p_p = period.offset(-k_b, "month")
                if p_p.start.year < 2025:
                    break
                if not np.any(
                    act_c
                    & (person("medicaid_ltss_setting", p_p) == settings.INSTITUTIONAL)
                ):
                    break
                prior_ms.append(p_p)
                if np.all(
                    np.asarray(
                        person(
                            "il_medicaid_ltss_is_redetermination_or_reapplication", p_p
                        ),
                        dtype=bool,
                    )[act_c]
                ):
                    break
            prior_ms.reverse()
            u_acc = np.zeros(person.count, dtype=np.float64)
            for p_p in prior_ms:
                p_red = np.asarray(
                    person("il_medicaid_ltss_is_redetermination_or_reapplication", p_p),
                    dtype=bool,
                )
                u_acc = np.where(p_red, 0.0, u_acc)
                p_b = compute_il_same_room_budgets64(
                    person, p_p, parameters, prior_used_res64=u_acc
                )
                p_lim = float(
                    parameters(
                        p_p
                    ).gov.hhs.medicaid.eligibility.long_term_care.financial.il.resources.individual
                )
                p_ind_ex_r = np.maximum(p_b["il_ind_res64"] - u_acc - p_lim, 0.0)
                p_ind_rem_r = np.maximum(
                    p_b["il_ind_res_off64"] - p_b["il_ind_ex64"], 0.0
                )
                p_met = (
                    act_c
                    & p_b["il_choose_ind"]
                    & (p_ind_ex_r > 0.0)
                    & (np.round(p_ind_ex_r, 6) <= np.round(p_ind_rem_r, 6))
                )
                u_acc = np.where(p_met, u_acc + p_ind_ex_r, u_acc)
            prior_used64 = np.where(act_c, u_acc, 0.0)
    else:
        prior_used64 = np.zeros(person.count, dtype=np.float64)
    il_ind_res_ok = np.round(
        np.maximum(ind_res64 - prior_used64 - il_ind_res_lim, 0.0), 6
    ) <= np.round(il_ind_rem64, 6)
    il_choose_ind = il_is_couple & il_ind_inc_ok & il_ind_res_ok
    return {
        "il_is_couple": il_is_couple,
        "il_choose_ind": il_choose_ind,
        "il_ind_ex64": il_ind_ex64,
        "il_cpl_ex64": il_cpl_ex64,
        "il_ind_off64": ind_off64,
        "il_ind_res_off64": res_ind_off64,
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
        u_gross_m64 = _b14_with_res64(
            person("medicaid_ltss_gross_unearned_income", p_m), u_res_m
        )
        ci_ulp = 2.0 * np.spacing(
            np.maximum(np.abs(np.asarray(ci_raw_m, dtype=np.float32)), 1.0)
        ).astype(np.float64)
        u_m_val = np.where(
            np.abs(u_raw_diff_m.astype(np.float64) - u_gross_m64) <= ci_ulp,
            u_gross_m64,
            _b14_recover_cents(u_raw_diff_m),
        )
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
    set_in_ps_ct = set()
    if ct_sim is not None:
        for vn in ct_inc_vars:
            vh = person.get_holder(vn)
            if vh is not None:
                ct_inc_input_ps[vn] = set(vh.get_input_periods(branch_name=ct_bn))
        coc_h_ct = person.get_holder("medicaid_ltss_cost_of_care")
        if coc_h_ct is not None:
            coc_in_ps_ct = set(coc_h_ct.get_input_periods(branch_name=ct_bn))
        set_h_ct = person.get_holder("medicaid_ltss_setting")
        if set_h_ct is not None:
            set_in_ps_ct = set(set_h_ct.get_input_periods(branch_name=ct_bn))

    def _ct_has_explicit_m(p_m):
        if ct_sim is None:
            return np.zeros(person.count, dtype=bool)
        if _is_reformed_in_tbs(
            getattr(ct_sim, "tax_benefit_system", None),
            "medicaid_ltss_countable_income",
            p_m,
        ):
            return np.ones(person.count, dtype=bool)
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
            is_discharged_m = np.zeros(person.count, dtype=bool)
            if p_m.start > period.start and p_m in set_in_ps_ct:
                is_discharged_m = (
                    person("medicaid_ltss_setting", p_m) != settings.INSTITUTIONAL
                )
            inc_fac_m = (
                _b14_with_res64(
                    person("medicaid_ltss_incurred_facility_care_expenses", p_m),
                    person(
                        "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                        p_m,
                    ),
                )
                if p_m.start <= period.start
                else np.zeros(person.count, dtype=np.float64)
            )
            if m_off == 0:
                proj_m = np.where(is_h_m | is_discharged_m, 0.0, coc_0)
            elif p_m in coc_in_ps_ct:
                coc_exp_m = np.asarray(
                    person("medicaid_ltss_cost_of_care_explicit_marker", p_m),
                    dtype=bool,
                )
                coc_m_val = _b14_with_res64(
                    person("medicaid_ltss_cost_of_care", p_m),
                    person("medicaid_ltss_cost_of_care_precision_residual", p_m),
                )
                proj_m = np.where(
                    is_h_m | is_discharged_m,
                    0.0,
                    np.where(coc_exp_m, coc_m_val, coc_0),
                )
            else:
                proj_m = np.where(is_h_m | is_discharged_m, 0.0, coc_0)
            b_ind_fac = b_ind_fac + np.where(inc_fac_m > 0.0, inc_fac_m, proj_m)
            if p_m.start <= period.start:
                b_ind_exp = b_ind_exp + _b14_with_res64(
                    person("medicaid_ltss_medically_needy_expenses", p_m),
                    person(
                        "medicaid_ltss_medically_needy_expenses_precision_residual", p_m
                    ),
                )
        # 42 C.F.R. § 435.831(f)(6) & CT-20-0003 p. 25 § C.2-3: carry unpaid
        # qualifying medical bills remaining above the immediately preceding
        # 6-month block's satisfied liability into the current block.
        ct_prior_carry_ind = np.zeros(person.count, dtype=np.float64)
        ct_prior_carry_cpl = np.zeros(person.count, dtype=np.float64)
        if ct_sim is not None:
            exp_h_ct_pr = person.get_holder("medicaid_ltss_medically_needy_expenses")
            exp_ps_ct_pr = (
                set(exp_h_ct_pr.get_input_periods(branch_name=ct_bn))
                if exp_h_ct_pr is not None
                else set()
            )
            p_pr_ct_start = b_start.offset(-ct_months_int, "month")
            pr_has_exp = any(
                p_pr_ct_start.offset(m_pr, "month") in exp_ps_ct_pr
                for m_pr in range(ct_months_int)
            )
            if pr_has_exp:
                pr_ind_app = np.zeros(person.count, dtype=np.float64)
                pr_ind_mnil = 0.0
                pr_cpl_app = np.zeros(person.count, dtype=np.float64)
                pr_cpl_mnil = 0.0
                pr_bills = np.zeros(person.count, dtype=np.float64)
                pr_any_inst = np.zeros(person.count, dtype=bool)
                for m_pr in range(ct_months_int):
                    p_pr = (
                        p_pr_ct_start.offset(m_pr, "month")
                        if m_pr > 0
                        else p_pr_ct_start
                    )
                    pr_any_inst |= (
                        person("medicaid_ltss_setting", p_pr) == settings.INSTITUTIONAL
                    )
                    try:
                        p_pr_ct = parameters(
                            p_pr
                        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ct.medically_needy
                        pr_ud = float(p_pr_ct.unearned_income_disregard)
                        pr_mi = float(p_pr_ct.income_level)
                        pr_mc = float(p_pr_ct.income_level_couple)
                    except Exception:
                        pr_ud = float(
                            p_cur.ct.medically_needy.unearned_income_disregard
                        )
                        pr_mi = float(p_cur.ct.medically_needy.income_level)
                        pr_mc = float(p_cur.ct.medically_needy.income_level_couple)
                    u_pr, e_pr, irwe_pr = _ct_month_income_irwe64(p_pr)
                    net_u_pr = np.maximum(u_pr - pr_ud, 0.0)
                    net_e_pr = 0.5 * np.maximum(e_pr - ct_e_base - irwe_pr, 0.0)
                    pr_ind_app = pr_ind_app + (net_u_pr + net_e_pr)
                    pr_ind_mnil += pr_mi
                    pr_cpl_app = pr_cpl_app + (
                        person.marital_unit.sum(net_u_pr)
                        + person.marital_unit.sum(net_e_pr)
                    )
                    pr_cpl_mnil += pr_mc
                    pr_bills = pr_bills + _b14_with_res64(
                        person("medicaid_ltss_medically_needy_expenses", p_pr),
                        person(
                            "medicaid_ltss_medically_needy_expenses_precision_residual",
                            p_pr,
                        ),
                    )
                pr_ind_ex = np.maximum(pr_ind_app - pr_ind_mnil, 0.0)
                pr_cpl_ex = np.maximum(pr_cpl_app - pr_cpl_mnil, 0.0)
                pr_cpl_bills = person.marital_unit.sum(pr_bills)
                ct_prior_carry_ind = np.where(
                    pr_any_inst & (np.round(pr_bills, 6) >= np.round(pr_ind_ex, 6)),
                    np.maximum(pr_bills - pr_ind_ex, 0.0),
                    0.0,
                )
                ct_prior_carry_cpl = np.where(
                    pr_any_inst & (np.round(pr_cpl_bills, 6) >= np.round(pr_cpl_ex, 6)),
                    np.maximum(pr_cpl_bills - pr_cpl_ex, 0.0),
                    0.0,
                )
        ind_6mo_ex64 = np.where(
            row_m, np.maximum(b_ind_app - b_ind_mnil, 0.0), ind_6mo_ex64
        )
        cpl_6mo_ex64 = np.where(
            row_m, np.maximum(b_cpl_app - b_cpl_mnil, 0.0), cpl_6mo_ex64
        )
        ind_6mo_off64 = np.where(
            row_m, b_ind_fac + b_ind_exp + ct_prior_carry_ind, ind_6mo_off64
        )
        cpl_6mo_off64 = np.where(
            row_m,
            person.marital_unit.sum(b_ind_fac)
            + person.marital_unit.sum(b_ind_exp)
            + ct_prior_carry_cpl,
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
    ct_cpl_both = ct_cpl_inc_ok & ct_cpl_res_ok
    ct_ind_count = person.marital_unit.sum(ct_ind_both.astype(np.int64))
    ct_cpl_count = np.where(ct_cpl_both, 2, 0)
    # Approved CT-20-0003 p. 12 § C.1(a)(i)(1): same-room institutional spouses
    # share ONE coherent living-arrangement election (individual vs couple)
    # favoring whichever qualifies more spouses (ties break to individual).
    ct_choose_ind = ct_is_couple & (ct_ind_count >= ct_cpl_count)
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
            # Honor the most recent explicit budget-start reset within the
            # continuous institutional spell before falling back to spell start
            # so e.g. a July offset=0 reset anchors August at offset=1.
            found_explicit_anchor = np.zeros(person.count, dtype=bool)
            spell_len = np.zeros(person.count, dtype=np.int64)
            still_auto = need_auto.copy()
            for k_step in range(1, 61):
                if not np.any(still_auto):
                    break
                p_chk = period.offset(-k_step, "month")
                s_chk = person("medicaid_ltss_setting", p_chk)
                in_s = still_auto & (s_chk == settings.INSTITUTIONAL)
                prev_raw_off = np.asarray(
                    person("me_medicaid_ltss_deductible_budget_start_offset", p_chk),
                    dtype=np.int64,
                )
                hit_anchor = in_s & (~found_explicit_anchor) & (prev_raw_off >= 0)
                if np.any(hit_anchor):
                    eff_off = np.where(
                        hit_anchor,
                        (prev_raw_off + k_step) % me_months_int,
                        eff_off,
                    )
                    found_explicit_anchor |= hit_anchor
                spell_len = np.where(in_s & (~found_explicit_anchor), k_step, spell_len)
                still_auto = in_s & (~found_explicit_anchor)
            eff_off = np.where(
                need_auto & (~found_explicit_anchor),
                spell_len % me_months_int,
                eff_off,
            )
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
        set_h_me = person.get_holder("medicaid_ltss_setting")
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
        set_in_ps_me = (
            set(set_h_me.get_input_periods(branch_name=bn_me))
            if set_h_me is not None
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
                    inc_fac_m = (
                        _b14_with_res64(
                            person(
                                "medicaid_ltss_incurred_facility_care_expenses", p_m
                            ),
                            person(
                                "medicaid_ltss_incurred_facility_care_expenses_precision_residual",
                                p_m,
                            ),
                        )
                        if p_m.start <= period.start
                        else np.zeros(person.count, dtype=np.float64)
                    )
                    is_h_m = np.asarray(
                        person("medicaid_ltss_is_hospital_inpatient", p_m), dtype=bool
                    )
                    is_discharged_me = np.zeros(person.count, dtype=bool)
                    if p_m.start > period.start and p_m in set_in_ps_me:
                        is_discharged_me = (
                            person("medicaid_ltss_setting", p_m)
                            != settings.INSTITUTIONAL
                        )
                    if m_off == 0:
                        proj_m = np.where(is_h_m | is_discharged_me, 0.0, coc_0)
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
                            is_h_m | is_discharged_me,
                            0.0,
                            np.where(coc_exp_m, coc_m_val, coc_0),
                        )
                    else:
                        proj_m = np.where(is_h_m | is_discharged_me, 0.0, coc_0)
                    blk_fac = blk_fac + np.where(inc_fac_m > 0.0, inc_fac_m, proj_m)
                    if p_m.start <= period.start:
                        nf_m_e, _ = _me_month_exp_pair64(p_m)
                        blk_nf_exp = blk_nf_exp + nf_m_e
                # 42 C.F.R. § 435.831(f)(6) & ME-20-0005 p. 21 § C.2.c: carry
                # unpaid qualifying medical bills remaining above a satisfied
                # prior 6-month NF block deductible into the current NF block.
                if exp_in_ps or fac_in_ps:
                    pr_end_nf = off_v + 1
                    pr_start_nf = pr_end_nf + me_months_int - 1
                    pr_sum_nf = np.zeros(person.count, dtype=np.float64)
                    for pb in range(pr_end_nf, pr_end_nf + me_months_int):
                        p_old = period.offset(-pb, "month")
                        if p_old in exp_in_ps or p_old in fac_in_ps:
                            nf_o, fac_o = _me_month_exp_pair64(p_old)
                            pr_sum_nf = pr_sum_nf + nf_o + fac_o
                    cpl_pr_sum_nf = person.marital_unit.sum(pr_sum_nf)
                    if np.any(row_nf & ((pr_sum_nf > 0.0) | (cpl_pr_sum_nf > 0.0))):
                        p_pr_nf_s = period.offset(-pr_start_nf, "month")
                        pr_ded_nf_i = np.zeros(person.count, dtype=np.float64)
                        pr_ded_nf_c = np.zeros(person.count, dtype=np.float64)
                        for m_pr in range(me_months_int):
                            p_pr = (
                                p_pr_nf_s.offset(m_pr, "month")
                                if m_pr > 0
                                else p_pr_nf_s
                            )
                            try:
                                p_pr_me = parameters(
                                    p_pr
                                ).gov.hhs.medicaid.eligibility.long_term_care.financial.me.medically_needy
                                pr_pil_i = float(p_pr_me.income_level)
                                pr_pil_c = float(p_pr_me.income_level_couple)
                            except Exception:
                                pr_pil_i = me_pil_ind
                                pr_pil_c = me_pil_cpl
                            pr_parts = _me_month_income_parts64(p_pr)
                            pr_ci_i, pr_ci_c = _me_abd_ci_from_parts(*pr_parts)
                            pr_ded_nf_i = pr_ded_nf_i + np.maximum(
                                pr_ci_i - pr_pil_i, 0.0
                            )
                            pr_ded_nf_c = pr_ded_nf_c + np.maximum(
                                pr_ci_c - pr_pil_c, 0.0
                            )
                        nf_ind_carry = np.where(
                            np.round(pr_sum_nf, 6) >= np.round(pr_ded_nf_i, 6),
                            np.maximum(pr_sum_nf - pr_ded_nf_i, 0.0),
                            0.0,
                        )
                        blk_nf_exp = blk_nf_exp + nf_ind_carry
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
                # 42 C.F.R. § 435.831(f)(6) & Maine Part 10 § 5(V): for a
                # recurring prior 6-month block, only unpaid bills remaining
                # above a SATISFIED preceding-period deductible carry over
                # (never unmet prior blocks where eligibility was not
                # established). For a first-application lookback (not a full
                # recurring prior 6-month institutional block), unused unpaid
                # bills incurred within the 3-month pre-application window
                # (§ 435.831(f)(3),(5)) may carry into the new block.
                pr_all_inst = np.ones(person.count, dtype=bool)
                for m_pr in range(me_months_int):
                    pr_all_inst &= pr_m_inst_list[m_pr]
                lookback_3mo_sum = np.zeros(person.count, dtype=np.float64)
                for pb_lb in range(
                    prior_block_end_off,
                    min(prior_block_end_off + 3, prior_block_end_off + me_months_int),
                ):
                    p_lb = period.offset(-pb_lb, "month")
                    if p_lb in exp_in_ps or p_lb in fac_in_ps:
                        nf_lb, fac_lb = _me_month_exp_pair64(p_lb)
                        lookback_3mo_sum = lookback_3mo_sum + nf_lb + fac_lb
                cpl_lb_sum = person.marital_unit.sum(lookback_3mo_sum)
                ind_carry = np.where(
                    np.round(prior_sum, 6) >= np.round(prior_ded_ind, 6),
                    np.maximum(prior_sum - prior_ded_ind, 0.0),
                    np.where(~pr_all_inst, lookback_3mo_sum, 0.0),
                )
                cpl_carry = np.where(
                    np.round(cpl_prior_sum, 6) >= np.round(prior_ded_cpl, 6),
                    np.maximum(cpl_prior_sum - prior_ded_cpl, 0.0),
                    np.where(~pr_all_inst, cpl_lb_sum, 0.0),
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
