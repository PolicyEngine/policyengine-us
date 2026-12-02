from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_groups import (
    adult_payment_standard,
    benefit_group_size,
    child_only_payment_standard,
    meets_citizenship,
    need_group_members,
    need_group_size,
    standards_parameters,
)


class or_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0530",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        size = spm_unit("spm_unit_size", period.this_year)
        return adult_payment_standard(size, p)

    def formula_2020_07_01(spm_unit, period, parameters):
        p = standards_parameters(period, parameters)
        person = spm_unit.members
        year = period.this_year
        in_need_group = need_group_members(person, period)
        eligible_citizenship = meets_citizenship(person, year, parameters)
        need_size = need_group_size(spm_unit, period, in_need_group)
        size = benefit_group_size(
            spm_unit, need_size, in_need_group & ~eligible_citizenship
        )
        has_adult = spm_unit.any(
            in_need_group & eligible_citizenship & person("is_adult", year)
        )
        household_size = spm_unit.household("household_size", year)
        amount = where(
            has_adult,
            adult_payment_standard(size, p),
            child_only_payment_standard(size, household_size, p),
        )
        return where(size > 0, amount, 0)
