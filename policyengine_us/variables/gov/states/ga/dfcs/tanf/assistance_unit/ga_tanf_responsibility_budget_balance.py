from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    is_parent_of,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    sum_monthly_sources,
    truncate_monthly_amount,
)


class ga_tanf_responsibility_budget_balance(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Georgia TANF responsibility budget balance for an ineligible parent or spouse"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1622/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1624/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
        # PDF pages 1,6
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-72.pdf#page=1",
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-79.pdf#page=2",
        "https://uscode.house.gov/us/usc/t26/s152/#c-3",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        is_child = person("ga_tanf_is_child", period)
        # Section 1205 does not consider the income of an SSI recipient or
        # of an ineligible child, so the budget covers adults outside the
        # unit who do not receive SSI: an ineligible parent (Section 1626)
        # and the spouse of a pregnant woman with no dependent children
        # (Section 1630). Both sections budget in the same steps.
        ineligible_adult = ~member & ~receives_ssi & ~is_child
        # An adult whose own child is not deprived has no child in the unit.
        # The same steps budget that adult's income as a member's spouse
        # (Section 1622) or a minor parent's own parent (Section 1624). An
        # unmarried partner is neither.
        left_out = person("ga_tanf_is_deprivation_excluded", period)
        related = person.marital_unit.any(member) | is_parent_of(
            person, period.this_year, member & is_child
        )
        ineligible_adult = ineligible_adult & (~left_out | related)
        # Steps 1-4: earnings less the standard work deduction, plus
        # unearned income.
        earned = person("ga_tanf_earned_income_after_disregard", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        income = spm_unit.sum((earned + unearned) * ineligible_adult)
        # Steps 5-7: the standard of need for the parent or spouse and the
        # people outside the unit who "are or could be claimed as tax
        # dependents".
        tax_dependent = person("is_tax_unit_dependent", period.this_year)
        # A person in the child role could be claimed, even when filing a
        # return, on meeting the federal age test in 26 U.S.C. 152(c)(3).
        # The caller reports anyone else whom another taxpayer could claim.
        # Section 1305's age rule limits who receives a Section 1635
        # allocation, not this count.
        irs = parameters(period).gov.irs.dependent.ineligible_age
        age = person("age", period.this_year)
        student = person("is_full_time_student", period.this_year)
        age_limit = where(student, irs.student, irs.non_student)
        disabled = person("is_permanently_and_totally_disabled", period.this_year)
        claimable = person("claimable_as_dependent_on_another_return", period.this_year)
        could_be_claimed = (is_child & ((age < age_limit) | disabled)) | claimable
        needs_size = spm_unit.sum(
            ineligible_adult | (~member & (tax_dependent | could_be_claimed))
        )
        # Step 5 explicitly includes unborn children in the adult's needs
        # regardless of whether Section 1205 includes them in the unit.
        if p.assistance_unit.unborn_child_counted:
            unborn = spm_unit.sum(person("current_pregnancies", period.this_year))
            needs_size = needs_size + unborn * spm_unit.any(ineligible_adult)
        standards = p.financial_standards
        needs = ga_tanf_standard_for_size(
            standards.standard_of_need, standards.max_table_size, needs_size
        )
        # Step 8: child support and alimony paid to people outside the home.
        support_paid = sum_monthly_sources(
            person, period, ["child_support_expense", "alimony_expense"]
        )
        support = spm_unit.sum(support_paid * ineligible_adult)
        # Step 10 distinguishes a deficit, an exact balance and a surplus.
        return truncate_monthly_amount(income - needs - support)
