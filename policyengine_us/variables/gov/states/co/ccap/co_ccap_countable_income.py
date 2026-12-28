from policyengine_us.model_api import *


class co_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program countable income"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=22",
        # PDF pages 54-55
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=54",
    )
    unit = USD
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.ccap.income.countable_income
        income = add(spm_unit, period, p.sources)
        paid = spm_unit.members("co_ccap_qualifying_child_support_paid", period)
        deduction = spm_unit.sum(max_(paid, 0))
        return income - p.deduct_qualifying_child_support * deduction
