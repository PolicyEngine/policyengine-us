from policyengine_us.model_api import *


class medicaid_ltss_excluded_impairment_related_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS excluded impairment-related work expenses"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Monthly impairment-related work expenses excluded from earned "
        "income in SSI-based Medicaid LTSS budgets. The person must meet "
        "the disability criteria without blindness and either be under "
        "65 or have received qualifying disability payments for the "
        "month before age 65 (20 CFR 416.1112(c)(6)). Blind work expenses "
        "under 20 CFR 416.1112(c)(8) are modeled separately via "
        "medicaid_ltss_blind_work_expenses (and mi_medicaid_ltss_blind_work_expenses "
        "for Michigan) in SSI-methodology medically needy states. Expenses are capped "
        "at this person's work income remaining outside a qualified "
        "income trust. Individual and couple budgets further cap the "
        "deduction at earnings left after the $20 and $65 exclusions; "
        "expenses cannot reduce unearned income. Disability and blindness use "
        "the existing annual facts (including active Title II SSDI under "
        "42 CFR 435.541(b) in MI, WI, RI, LA, WV, and MD); Michigan, "
        "Wisconsin, Rhode Island, Louisiana, West Virginia, and Maryland "
        "honor explicit monthly_age inputs when supplied (falling back to "
        "annual age when omitted)."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-976.htm",
    )

    def formula(person, period, parameters):
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_ltss_month_age,
            resolve_ssdi_monthly_amount64,
        )

        state = person.household("state_code", period)
        states = state.possible_values
        sim_ir = getattr(person, "simulation", None)
        bn_ir = getattr(sim_ir, "branch_name", "default")
        b9_state = (
            (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MN)
        )
        mn_smrt = (state == states.MN) & np.asarray(
            person("mn_medicaid_ltss_has_ssa_or_smrt_disability_certification", period),
            dtype=bool,
        )
        mn_ssi_dis = np.zeros(person.count, dtype=bool)
        if np.any(state == states.MN):
            mn_ssi_dis = (state == states.MN) & np.asarray(
                person("is_ssi_disabled", period.this_year), dtype=bool
            )
        ssdi_ended = np.asarray(
            person("medicaid_ltss_ssdi_entitlement_ended", period), dtype=bool
        )
        ssdi_active = (
            resolve_ssdi_monthly_amount64(person, period, branch_name=bn_ir) > 0
        ) & (~ssdi_ended)
        if np.any(state == states.MN):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_financial_pathway import (
                ssdi_active_in_period,
            )

            ssdi_active = where(
                state == states.MN,
                ssdi_active_in_period(person, period),
                ssdi_active,
            )
        disabled = (
            person("meets_ssi_disability_criteria", period.this_year)
            | mn_ssi_dis
            | (b9_state & ssdi_active)
            | mn_smrt
        )
        blind = person("is_blind", period.this_year)
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        yr = period.this_year
        eff_age = person("age", yr)
        age_exp = np.asarray(
            person("medicaid_ltss_age_explicit_marker", yr), dtype=bool
        )
        by_exp = np.asarray(
            person("medicaid_ltss_birth_year_explicit_marker", yr), dtype=bool
        )
        bm = person("social_security_birth_month", yr)
        bd = person("social_security_birth_day", yr)
        cur_m = period.start.month
        if np.any(by_exp & ~age_exp):
            by = person("birth_year", yr)
            use_by = by_exp & ~age_exp & (by > 0)
            raw_by_age = np.where(use_by, period.start.year - by, eff_age)
            eff_bm = np.where(bm > 0, bm, 7)
            eff_bd = np.where(bm > 0, np.where(bd > 0, bd, 15), 1)
            before_bday = (cur_m < eff_bm) | ((cur_m == eff_bm) & (eff_bd > 2))
            eff_age = np.where(use_by & before_bday, raw_by_age - 1, raw_by_age)
        if np.any(age_exp & (bm > 0)):
            use_bm_on_age = age_exp & (bm > 0)
            eff_bd_a = np.where(bd > 0, bd, 15)
            before_bday_a = (cur_m < bm) | ((cur_m == bm) & (eff_bd_a > 2))
            eff_age = np.where(use_bm_on_age & before_bday_a, eff_age - 1, eff_age)
        below_aged_threshold = eff_age < aged_threshold
        month_age_state = (
            b9_state
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
        )
        if np.any(month_age_state):
            m_age, m_age_sup = compute_ltss_month_age(person, period, branch_name=bn_ir)
            below_aged_threshold = where(
                month_age_state & m_age_sup,
                m_age < aged_threshold,
                below_aged_threshold,
            )
        qualifying_prior_receipt = person(
            "medicaid_ltss_received_disability_payments_before_age_65", period
        ) | (
            (state == states.PA)
            & person("pa_medicaid_ltss_prior_disability_medicaid_before_age_65", period)
        )
        eligible = disabled & ~blind & (below_aged_threshold | qualifying_prior_receipt)
        expenses = max_(
            person("medicaid_ltss_impairment_related_work_expenses", period), 0
        )
        earned = person("medicaid_ltss_qit_adjusted_earned_income", period)
        if np.any(state == states.MD):
            md_seas = person(
                "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income",
                period.this_year,
            )
            earned = where(
                (state == states.MD) & (md_seas >= 0),
                max_(md_seas * 0.5 / 6.0, 0),
                earned,
            )
        return where(eligible, min_(expenses, earned), 0)
