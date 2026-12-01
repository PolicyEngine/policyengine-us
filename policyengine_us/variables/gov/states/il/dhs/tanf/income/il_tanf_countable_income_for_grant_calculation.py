from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.il_tanf_payment_level_for_grant_calculation import (
    il_tanf_regional_payment_level,
    il_tanf_round_payment_level,
)


class il_tanf_countable_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15884",  # PM 10-04-02
        "https://www.dhs.state.il.us/page.aspx?item=15885",  # WAG 10-04-02
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            [
                "il_tanf_countable_earned_income_for_grant_calculation",
                "il_tanf_countable_unearned_income",
            ],
        )
        person = spm_unit.members
        excluded_parent = person("is_tax_unit_head_or_spouse", period) & ~person(
            "il_tanf_payment_eligible_parent", period
        )
        excluded_child = (
            person("is_tax_unit_dependent", period)
            & (person("monthly_age", period) < 18)
            & ~person("il_tanf_payment_eligible_child", period)
        )
        excluded_count = spm_unit.sum(excluded_parent | excluded_child)
        total_size = spm_unit("il_tanf_assistance_unit_size", period) + excluded_count
        p = parameters(period).gov.states.il.dhs.tanf.payment_level
        if p.regional_in_effect:
            payment_level = il_tanf_regional_payment_level(
                spm_unit, period, p.regional, total_size, "amount"
            )
        else:
            fpg = il_tanf_monthly_fpg(spm_unit, period, parameters, total_size)
            payment_level = il_tanf_round_payment_level(p.rate * fpg)
        diversion_allowance = payment_level * excluded_count / max_(total_size, 1)

        excluded_earned = spm_unit.sum(
            where(excluded_parent, person("il_tanf_gross_earned_income", period), 0)
        )
        excluded_unearned = spm_unit.sum(
            where(excluded_parent, person("il_tanf_gross_unearned_income", period), 0)
        )
        gross_earned = spm_unit("il_tanf_countable_gross_earned_income", period)
        care = spm_unit("il_tanf_childcare_deduction", period)
        # With no payer breakdown, apportion the unit care costs by gross earnings.
        excluded_earned_share = np.divide(
            excluded_earned,
            gross_earned,
            out=np.zeros_like(gross_earned),
            where=gross_earned > 0,
        )
        excluded_net = max_(
            excluded_earned - care * np.clip(excluded_earned_share, 0, 1), 0
        )
        available = min_(max_(excluded_net + excluded_unearned, 0), max_(income, 0))
        return income - min_(diversion_allowance, available)
