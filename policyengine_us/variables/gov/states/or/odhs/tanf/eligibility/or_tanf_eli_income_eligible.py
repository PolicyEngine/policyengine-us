from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import (
    or_tanf_standard,
    round_or_tanf_amount,
)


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
        return round_or_tanf_amount(countable_income) < eli_limit

    def formula_2017_04_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        has_adult = spm_unit.any(
            person("or_tanf_need_group_member", period)
            & person("is_adult", period.this_year)
        )
        # Each amount in the two ELI charts is twice the payment standard. The
        # adult chart goes by need group size, the child-only chart by benefit
        # group size and household size.
        size = where(
            has_adult,
            spm_unit("or_tanf_need_group_size", period),
            spm_unit("or_tanf_benefit_group_size", period),
        )
        household_size = spm_unit.household("household_size", period.this_year)
        standard = or_tanf_standard(size, household_size, has_adult, p)
        eli_limit = standard * p.income.eli_multiplier
        countable_income = spm_unit("or_tanf_countable_income", period)
        return round_or_tanf_amount(countable_income) < eli_limit
