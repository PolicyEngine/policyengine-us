from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    from_income_year,
    return_agi,
    worksheet_step,
)


class pell_grant_primary_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Pell Grant head total income"
    documentation = (
        "Total income of a dependent student's parents, or of an independent "
        "student and spouse, under the Student Aid Index formula (line 3 of "
        "Formulas A, B and C): adjusted gross income plus the head's and "
        "spouse's untaxed income and benefits, plus the foreign earned income "
        "exclusion, minus education credits. The model has no inputs for "
        "taxable college grant and scholarship aid or Federal Work-Study "
        "earnings, the other excludable income. Like the Pell Grant "
        "eligibility step, it uses the award year's tax data in place of the "
        "second preceding tax year's unless "
        "pell_grant_uses_second_preceding_tax_year is true. "
        "Before the Student Aid Index applies, "
        "it is an input."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087vv/#a",
        "https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            return 0

        def amount(year):
            agi = return_agi(tax_unit, period, year, parameters)
            untaxed_income = tax_unit_non_dep_add(
                tax_unit, year, p.sai.income.untaxed_income_sources
            )
            # Schedule 1 line 8d is Form 2555 line 45, which leaves out the line 50
            # housing deduction; the formula counts its absolute value.
            foreign_income_exclusion = np.abs(
                tax_unit("section_911_excluded_income", year)
                - tax_unit("foreign_housing_deduction", year)
            )
            excludable_income = add(
                tax_unit, year, p.sai.income.excludable_income_sources
            )
            return worksheet_step(
                tax_unit,
                period,
                agi + untaxed_income + foreign_income_exclusion - excludable_income,
            )

        return from_income_year(tax_unit, period, amount)
