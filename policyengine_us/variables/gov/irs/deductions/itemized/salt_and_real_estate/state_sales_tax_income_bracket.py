from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)


class state_sales_tax_income_bracket(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "State Sales Tax Income Bracket"
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=5"

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.state_sales_tax_table
        person = tax_unit.members
        # Page 5 of the 2025 Schedule A instructions starts from the AGI on
        # this return and adds the filer's nontaxable items. Dependents count
        # only in family size. A person who files alone is the filer even if
        # someone else claims them. On a return marked separate, the model's
        # AGI still includes the spouse's income, because irs_gross_income
        # counts every member who isn't a dependent, so the spouse's
        # nontaxable items count too.
        filer = charitable_deduction_eligible_members(tax_unit, period) | (
            person("is_tax_unit_spouse", period)
            & ~person("is_tax_unit_dependent", period)
        )
        income = 0
        for source in p.income_sources:
            variable = tax_unit.entity.get_variable(source, check_existence=True)
            if variable.entity.is_person:
                amount = tax_unit.sum(where(filer, person(source, period), 0))
            else:
                amount = add(tax_unit, period, [source])
            income = income + amount
        # The part of the filers' Social Security that section 86 leaves out
        # of this return's AGI. Section 86 runs once per return on the head's
        # and spouse's benefits, so take its taxable amount whole. Adding
        # each person's allocated share instead can miss a row's threshold
        # by a rounding error.
        social_security = tax_unit.sum(
            where(filer, person("social_security", period), 0)
        )
        taxable_social_security = tax_unit("tax_unit_taxable_social_security", period)
        income = income + max_(0, social_security - taxable_social_security)
        return p.income_bracket.calc(income)
