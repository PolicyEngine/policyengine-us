from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import or_tanf_support_transfer


class or_tanf_adjusted_income_person(Variable):
    value_type = float
    entity = Person
    label = "Oregon TANF adjusted income for each person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=274860",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0080",
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.income
        earned = person("tanf_gross_earned_income", period)
        unearned = person(
            "tanf_gross_unearned_income", period
        ) + or_tanf_support_transfer(person, period, parameters)
        disregard = person("or_tanf_child_support_disregard_person", period)
        adjusted_earned = earned * (1 - p.earned_income_disregard_rate)
        adjusted_income = max_(adjusted_earned + unearned - disregard, 0)
        return adjusted_income * person("or_tanf_need_group_member", period)
