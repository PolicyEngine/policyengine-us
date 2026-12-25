from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import round_or_tanf_amount


class or_tanf_countable_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF countable income eligible"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
        "https://oregon.public.law/rules/oar_461-155-0030",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        has_adult = spm_unit.any(
            person("or_tanf_need_group_member", period)
            & person("is_adult", period.this_year)
        )
        # The limits modeled here are for need groups with an adult. Other need
        # groups keep the limit for the whole unit.
        size = where(
            has_adult,
            spm_unit("or_tanf_need_group_size", period),
            spm_unit("spm_unit_size", period.this_year),
        )
        max_size = p.maximum_need_group_size
        # The group size is 0 when nobody is left in the group, and for units
        # in other states. The table starts at one person.
        size_capped = np.clip(size, 1, max_size)
        additional_people = max_(size - max_size, 0)

        countable_income = spm_unit("or_tanf_countable_income", period)
        countable_limit = (
            p.income.countable_income_limit.amount[size_capped]
            + additional_people * p.income.countable_income_limit.additional_person
        )
        return round_or_tanf_amount(countable_income) < countable_limit
