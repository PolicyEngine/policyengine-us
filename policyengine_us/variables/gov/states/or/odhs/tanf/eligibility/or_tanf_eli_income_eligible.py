from policyengine_us.model_api import *


class or_tanf_eli_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF ELI income eligible"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        countable_income = spm_unit("or_tanf_countable_income", period)
        payment_standard = spm_unit("or_tanf_payment_standard", period)
        eli_limit = payment_standard * p.income.eli_multiplier
        return countable_income < eli_limit

    def formula_2020_07_06(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        # Use the SPM unit to approximate the need group for the ELI limit.
        need_group_size = spm_unit("spm_unit_size", period.this_year)
        max_size = p.maximum_need_group_size
        base_amount = p.payment_standard.amount[min_(need_group_size, max_size)]
        additional_people = max_(need_group_size - max_size, 0)
        additional_amount = additional_people * p.payment_standard.additional_person
        eli_limit = (base_amount + additional_amount) * p.income.eli_multiplier
        countable_income = spm_unit("or_tanf_countable_income", period)
        return countable_income < eli_limit
