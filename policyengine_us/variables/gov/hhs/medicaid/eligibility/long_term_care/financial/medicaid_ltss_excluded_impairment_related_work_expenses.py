from policyengine_us.model_api import *


class medicaid_ltss_excluded_impairment_related_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS claimant-qualified impairment-related work expenses"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Derives the impairment-related work expenses available for an "
        "ordinary Delaware earned-income budget. The person must meet "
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
        "the existing annual facts; Michigan, Wisconsin, and Rhode Island "
        "honor explicit monthly_age inputs when supplied (falling back to "
        "annual age when omitted)."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0976.htm",
    )

    def formula_2026_01_01(person, period, parameters):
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
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.MN)
        )
        mn_smrt = (state == states.MN) & np.asarray(
            person("mn_medicaid_ltss_has_ssa_or_smrt_disability_certification", period),
            dtype=bool,
        )
        mn_ssi_dis = (
            (state == states.MN)
            & np.asarray(person("is_ssi_disabled", period.this_year), dtype=bool)
            if np.any(state == states.MN)
            else np.zeros(person.count, dtype=bool)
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
        ann_below = person("age", period.this_year) < aged_threshold
        if np.any(b9_state):
            m_age, m_age_sup = compute_ltss_month_age(person, period, branch_name=bn_ir)
            below_aged_threshold = where(
                b9_state & m_age_sup, m_age < aged_threshold, ann_below
            )
        else:
            below_aged_threshold = ann_below
        qualifying_prior_receipt = person(
            "medicaid_ltss_received_disability_payments_before_age_65", period
        )
        eligible = disabled & ~blind & (below_aged_threshold | qualifying_prior_receipt)
        expenses = max_(
            person("medicaid_ltss_impairment_related_work_expenses", period), 0
        )
        earned = person("medicaid_ltss_qit_adjusted_earned_income", period)
        return where(eligible, min_(expenses, earned), 0)
