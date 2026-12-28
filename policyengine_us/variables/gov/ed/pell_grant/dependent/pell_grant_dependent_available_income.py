from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    from_income_year,
    worksheet_step,
)


class pell_grant_dependent_available_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant dependent student total income"
    documentation = (
        "A dependent student's total income under the Student Aid Index "
        "formula (Formula A line 22): the adjusted gross income on the "
        "student's own return plus the student's untaxed income and benefits. "
        "A student claimed as a dependent cannot claim education credits, and "
        "the model has no inputs for taxable college grant and scholarship aid "
        "or Federal Work-Study earnings, so no excludable income is "
        "subtracted. The model also has no input for the student's foreign "
        "income exclusion (Formula A line f). Before the Student Aid Index "
        "applies, it is an input."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087vv/#a",
        "https://uscode.house.gov/us/usc/t26/s25A/#g-3",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            return 0

        def amount(year):
            agi = person("dependent_adjusted_gross_income", year)
            untaxed_income = add(person, year, p.sai.income.untaxed_income_sources)
            return worksheet_step(person, period, agi + untaxed_income)

        return from_income_year(person, period, amount)
