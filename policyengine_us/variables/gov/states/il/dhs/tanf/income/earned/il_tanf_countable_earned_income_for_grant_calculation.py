from policyengine_us.model_api import *


class il_tanf_countable_earned_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15868",
        "https://www.dhs.state.il.us/page.aspx?item=15870",
        "https://www.dhs.state.il.us/page.aspx?item=15234",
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
        enrolled = spm_unit("is_tanf_enrolled", period)
        gross = max_(spm_unit("il_tanf_countable_gross_earned_income", period), 0)
        care = spm_unit("il_tanf_childcare_deduction", period)
        # Active cases drop cents from the exemption before subtracting care.
        active_countable = max_(gross - np.floor(p.rate * gross) - care, 0)
        applicant_countable = (
            il_tanf_countable_earned_income_for_grant_calculation.formula(
                spm_unit, period, parameters
            )
        )
        return where(enrolled, active_countable, applicant_countable)
