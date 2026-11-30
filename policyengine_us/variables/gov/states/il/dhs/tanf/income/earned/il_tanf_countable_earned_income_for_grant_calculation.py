from policyengine_us.model_api import *


class il_tanf_countable_earned_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",  # PM 10-02-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=15882",  # PM 10-04-01
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.income.disregard

        countable_gross_earned_income = spm_unit(
            "il_tanf_countable_gross_earned_income", period
        )
        childcare_deduction = spm_unit("il_tanf_childcare_deduction", period)
        adjusted_earned_income = max_(
            countable_gross_earned_income - childcare_deduction, 0
        )
        adjusted_earned_income_disregard = p.rate * adjusted_earned_income
        return max_(adjusted_earned_income - adjusted_earned_income_disregard, 0)

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.income.disregard
        gross_earned_income = spm_unit("il_tanf_countable_gross_earned_income", period)
        person = spm_unit.members
        ineligible_parent = person("is_tax_unit_head_or_spouse", period) & ~person(
            "il_tanf_payment_eligible_parent", period
        )
        ineligible_parent_earnings = spm_unit.sum(
            where(ineligible_parent, person("il_tanf_gross_earned_income", period), 0)
        )
        disregard = p.rate * max_(gross_earned_income - ineligible_parent_earnings, 0)
        care_disregard = spm_unit("il_tanf_childcare_deduction", period)
        return max_(gross_earned_income - disregard - care_disregard, 0)
