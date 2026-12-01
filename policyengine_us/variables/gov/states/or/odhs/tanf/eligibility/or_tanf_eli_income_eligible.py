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

    def formula_2020_07_01(spm_unit, period, parameters):
        p = standards_parameters(period, parameters)
        person = spm_unit.members
        year = period.this_year
        in_need_group = need_group_members(person, period)
        need_size = need_group_size(spm_unit, period, in_need_group)
        has_adult = spm_unit.any(in_need_group & person("is_adult", year))
        eligible_citizenship = meets_citizenship(person, year, parameters)
        benefit_size = benefit_group_size(
            spm_unit, need_size, in_need_group & ~eligible_citizenship
        )
        household_size = spm_unit.household("household_size", year)
        # Both ELI tables list twice the corresponding payment amounts.
        # The adult table uses need size, and the child-only table uses benefit size.
        amount = where(
            has_adult,
            adult_payment_standard(need_size, p),
            child_only_payment_standard(benefit_size, household_size, p),
        )
        eli_limit = amount * p.income.eli_multiplier
        countable_income = spm_unit("or_tanf_countable_income", period)
        return (need_size > 0) & (eli_limit > 0) & (countable_income < eli_limit)
