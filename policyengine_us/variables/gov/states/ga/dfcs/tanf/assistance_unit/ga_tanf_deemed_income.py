from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)


class ga_tanf_deemed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF income deemed from an ineligible parent"
    unit = USD
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1626/"
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        # Section 1205 does not consider the income of an SSI recipient or
        # of an ineligible child, so the budget covers adults outside the
        # unit who do not receive SSI.
        ineligible_parent = ~member & ~receives_ssi & ~is_dependent
        # Steps 1-4: earnings less the standard work deduction, plus
        # unearned income.
        earned = person("ga_tanf_earned_income_after_disregard", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        income = spm_unit.sum((earned + unearned) * ineligible_parent)
        # Steps 5-7: the standard of need for the parent and the tax
        # dependents outside the unit.
        needs_size = spm_unit.sum(ineligible_parent | (~member & is_dependent))
        needs = ga_tanf_standard_for_size(
            p.standard_of_need, p.max_table_size, needs_size
        )
        # Step 8: child support and alimony paid to people outside the home.
        support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
        support = spm_unit.sum(support_paid * ineligible_parent)
        # Step 10: only a surplus is deemed to the unit.
        return max_(income - needs - support, 0)
