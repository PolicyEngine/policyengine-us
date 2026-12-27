from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import or_tanf_standard


class or_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        size = spm_unit("spm_unit_size", period.this_year)
        max_size = p.maximum_need_group_size
        size_capped = np.clip(size, 1, max_size)
        additional_people = max_(size - max_size, 0)
        base_amount = p.payment_standard.amount[size_capped]
        additional_amount = additional_people * p.payment_standard.additional_person
        return base_amount + additional_amount

    def formula_2017_04_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        has_adult = spm_unit.any(
            person("or_tanf_benefit_group_member", period)
            & person("is_adult", period.this_year)
        )
        has_adult |= spm_unit("or_tanf_child_support_unsettled", period.this_year)
        return or_tanf_standard(
            spm_unit("or_tanf_benefit_group_size", period),
            spm_unit.household("household_size", period.this_year),
            has_adult,
            p,
        )
