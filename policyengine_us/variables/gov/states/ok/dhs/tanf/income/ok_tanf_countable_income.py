from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_dependent_care_deduction import (
    earnings_after_care,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_income_from_outside_case import (
    outside_income_beside,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_child_support_income import (
    allocate_support,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_is_assistance_unit_member import (
    _receives_ssi,
)


def member_unearned_income(person, period, member, parameters):
    gross = person("tanf_gross_unearned_income", period)
    if (period.start.year, period.start.month) < (2015, 10):
        return gross
    # OAC 340:10-3-26(2). Outside-case income already includes an SSI
    # adult's receipts unless a child was left out. Only in the latter
    # case do we need the explicit allocation to an included child.
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    adult = (person("age", period.this_year) >= limit) & ~person(
        "is_tax_unit_dependent", period.this_year
    )
    outside = person("ok_tanf_adult_outside_case", period)
    excluded_child = person.spm_unit.any(~member & ~adult & ~outside)
    # An adult explicitly outside the case still contributes support even
    # with an excluded child, so never transfer those receipts again.
    needs_transfer = excluded_child & ~outside & _receives_ssi(person, period)
    receipts = person("child_support_received", period)
    routed = allocate_support(person, period, receipts, needs_transfer)
    return gross + (routed - receipts)


class ok_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8",
        # PDF pages 564-565
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564",
        # The income of somebody on SSI doesn't count: 2022 packet, item 15
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=35",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-39: Unearned income counted at gross amount
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unearned_income = spm_unit.sum(
            member * member_unearned_income(person, period, member, parameters)
        )
        earned_income = spm_unit("ok_tanf_countable_earned_income", period)
        # OAC 340:10-3-33(b) exempts dependent care expenses from earnings.
        earned_after_care = earnings_after_care(spm_unit, period, earned_income)
        # OAC 340:10-3-57(e)(5) adds what counts from adults outside the case.
        outside_income = outside_income_beside(
            spm_unit, period, parameters, earned_income
        )
        return max_(earned_after_care + unearned_income + outside_income, 0)
