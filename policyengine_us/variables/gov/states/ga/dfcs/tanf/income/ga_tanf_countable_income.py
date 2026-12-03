from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._spouse_allocation import (
    spousal_allocation,
)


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
        person = spm_unit.members
        earned = person("ga_tanf_earned_income_after_disregard", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        care = spm_unit("ga_tanf_childcare_deduction", period)
        net_earned = max_(spm_unit.sum(earned) - care, 0)
        allocation = spousal_allocation(
            spm_unit, period, parameters, earned, unearned, care
        )
        net_income = net_earned + spm_unit.sum(unearned) - allocation

        p = parameters(period).gov.states.ga.dfcs.tanf.income
        net_cents = np.rint(net_income * 100)
        return where(p.round_net_income, np.floor((net_cents + 50) / 100), net_income)
