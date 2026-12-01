from policyengine_us.model_api import *


class or_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-140-0010",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=2",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        child_support_disregard = spm_unit("or_tanf_child_support_disregard", period)
        # Gross unearned income includes signed support entries. Reverse
        # negative entries person by person to count only positive payments.
        support = spm_unit.members("child_support_received", period)
        negative_support = spm_unit.sum(max_(-support, 0))
        countable_unearned = max_(
            gross_unearned + negative_support - child_support_disregard, 0
        )
        return gross_earned + countable_unearned
