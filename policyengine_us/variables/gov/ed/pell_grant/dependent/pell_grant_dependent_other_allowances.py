from policyengine_us.model_api import *


class pell_grant_dependent_other_allowances(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent other allowances"
    documentation = (
        "A dependent student's income tax paid and payroll tax allowance "
        "(Formula A lines 23 and 24 of the Student Aid Index formula). The "
        "income protection allowance and the allowance for the parents' "
        "negative available income are added in "
        "pell_grant_dependent_allowances. Before the Student Aid Index "
        "applies, it is an input."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087oo#g",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=13",
    )

    def formula(person, period, parameters):
        if not parameters(period).gov.ed.pell_grant.uses_sai:
            return 0
        # Both lines come from a dependent student's own return.
        is_dependent = person("is_tax_unit_dependent", period)
        allowances = add(
            person,
            period,
            [
                "pell_grant_dependent_income_tax_paid",
                "pell_grant_dependent_payroll_tax_allowance",
            ],
        )
        return where(is_dependent, allowances, 0)
