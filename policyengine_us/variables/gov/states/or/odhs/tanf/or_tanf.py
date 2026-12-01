from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_groups import (
    benefit_group_size,
    meets_citizenship,
    need_group_members,
    need_group_size,
)


def payment(spm_unit, period, adjusted_income, minimum_benefit):
    standard = spm_unit("or_tanf_payment_standard", period)
    amount = min_(max_(standard - adjusted_income, 0), standard)
    return where(amount >= minimum_benefit, amount, 0)


class or_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-165-0060",
    )
    defined_for = "or_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        adjusted_income = spm_unit("or_tanf_adjusted_income", period)
        return payment(spm_unit, period, adjusted_income, p.minimum_benefit)

    def formula_2020_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        year = period.this_year
        in_need_group = need_group_members(person, period)
        eligible_citizenship = meets_citizenship(person, year, parameters)
        ineligible_noncitizen = in_need_group & ~eligible_citizenship
        need_size = need_group_size(spm_unit, period, in_need_group)
        benefit_size = benefit_group_size(spm_unit, need_size, ineligible_noncitizen)
        benefit_share = max_(benefit_size, 0) / max_(need_size, 1)

        earned = person("tanf_gross_earned_income", period)
        unearned = person("tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period, options=[DIVIDE])
        total_support = spm_unit.sum(child_support)
        excluded_support = spm_unit.sum(where(ineligible_noncitizen, child_support, 0))
        # Allocate the modeled group disregard by each recipient's share of support.
        support_share = excluded_support / where(total_support > 0, total_support, 1)
        excluded_disregard = (
            spm_unit("or_tanf_child_support_disregard", period) * support_share
        )
        excluded_income = spm_unit.sum(
            where(
                ineligible_noncitizen,
                earned * (1 - p.income.earned_income_disregard_rate) + unearned,
                0,
            )
        )
        reduction = (1 - benefit_share) * max_(excluded_income - excluded_disregard, 0)
        adjusted_income = spm_unit("or_tanf_adjusted_income", period)
        income_for_payment = adjusted_income - min_(reduction, max_(adjusted_income, 0))
        return payment(spm_unit, period, income_for_payment, p.minimum_benefit)
