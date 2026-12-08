from policyengine_us.model_api import *


class dependent_net_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent's net unearned income for Kiddie Tax"
    unit = USD
    documentation = (
        "Net unearned income subject to the parents' tax rate under IRC "
        "1(g)(4) (Form 8615, line 5): the lesser of the child's taxable "
        "income or unearned income in excess of twice the IRC 63(c)(5)(A) "
        "dependent standard deduction floor, when dependent_kiddie_tax_applies "
        "is true."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/1#g_4",
        "https://www.irs.gov/pub/irs-prior/i8615--2025.pdf#page=2",
    )

    def formula(person, period, parameters):
        applies = person("dependent_kiddie_tax_applies", period)
        unearned_income = person("dependent_unearned_income", period)
        taxable_income = person("dependent_taxable_income", period)
        threshold = 2 * parameters(period).gov.irs.deductions.standard.dependent.amount
        return where(
            applies,
            min_(taxable_income, max_(0, unearned_income - threshold)),
            0,
        )
