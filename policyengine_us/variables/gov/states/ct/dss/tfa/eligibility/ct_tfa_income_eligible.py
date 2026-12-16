from policyengine_us.model_api import *


class ct_tfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Connecticut Temporary Family Assistance (TFA) due to income"
    definition_period = MONTH
    reference = (
        # PDF pages 10, 45
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-plan-2021-2023--draft.pdf#page=46",
    )
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.income
        is_tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        need_standard = spm_unit("ct_tfa_need_standard", period)

        countable_income_at_application = spm_unit(
            "ct_tfa_countable_income_at_application", period
        )
        income_eligible_at_application = where(
            p.applicant.strict_need_test,
            countable_income_at_application < need_standard,
            countable_income_at_application <= need_standard,
        )

        gross_earnings = add(spm_unit, period, ["tanf_gross_earned_income"])
        fpg = spm_unit("tanf_fpg", period)
        fpg_limit = p.recipient.income_limit_rate * fpg
        countable_unearned_income = spm_unit("ct_tfa_countable_unearned_income", period)
        unearned_income_eligible = where(
            p.recipient.unearned_need_test,
            countable_unearned_income < need_standard,
            True,
        )
        income_eligible_at_grant_calculation = (
            gross_earnings <= fpg_limit
        ) & unearned_income_eligible
        return where(
            is_tanf_enrolled,
            income_eligible_at_grant_calculation,
            income_eligible_at_application,
        )
