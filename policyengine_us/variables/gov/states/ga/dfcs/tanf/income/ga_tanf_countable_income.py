from policyengine_us.model_api import *


class ga_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF countable income"
    unit = USD
    definition_period = MONTH
    # PDF pages 278-280, 285-286
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=278"
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        earned_after_disregard = add(
            spm_unit, period, ["ga_tanf_earned_income_after_disregard"]
        )
        childcare_deduction = spm_unit("ga_tanf_childcare_deduction", period)
        net_earned = max_(earned_after_disregard - childcare_deduction, 0)
        unearned = add(spm_unit, period, ["ga_tanf_gross_unearned_income"])
        net_income = net_earned + unearned

        p = parameters(period).gov.states.ga.dfcs.tanf.income
        return where(p.round_net_income, np.floor(net_income + 0.5), net_income)
