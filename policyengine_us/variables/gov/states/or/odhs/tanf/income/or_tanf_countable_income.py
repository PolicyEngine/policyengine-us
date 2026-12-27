from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import or_tanf_support_transfer


class or_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oregon.public.law/rules/oar_461-140-0010",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0530",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        counts = person("or_tanf_need_group_member", period)
        gross_earned = spm_unit.sum(person("tanf_gross_earned_income", period) * counts)
        gross_unearned = spm_unit.sum(
            (
                person("tanf_gross_unearned_income", period)
                + or_tanf_support_transfer(person, period, parameters)
            )
            * counts
        )
        child_support_disregard = spm_unit("or_tanf_child_support_disregard", period)
        countable_unearned = max_(gross_unearned - child_support_disregard, 0)
        return gross_earned + countable_unearned
