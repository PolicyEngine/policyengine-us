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
        # this return and adds the taxpayer's nontaxable items: the head's,
        # and the spouse's on a joint return ("If married filing separately,
        # don't include your spouse's income"). A person who files alone is
        # the taxpayer even if someone else claims them. Dependents count in
        # family size.
        taxpayer = charitable_deduction_eligible_members(tax_unit, period)
        income = 0
        for source in p.income_sources:
            variable = tax_unit.entity.get_variable(source, check_existence=True)
            if variable.entity.is_person:
                amount = tax_unit.sum(where(taxpayer, person(source, period), 0))
            else:
                amount = add(tax_unit, period, [source])
            income = income + amount
        # The part of the taxpayer's Social Security that section 86 leaves
        # out of this return's AGI. Section 86 runs once per return, so take
        # its taxable amount whole and subtract only what the model allocates
        # to a spouse who files separately. Adding each person's allocated
        # share instead can miss a row's threshold by a rounding error.
        social_security = tax_unit.sum(
            where(taxpayer, person("social_security", period), 0)
        )
        taxable_social_security = tax_unit(
            "tax_unit_taxable_social_security", period
        ) - tax_unit.sum(where(taxpayer, 0, person("taxable_social_security", period)))
        income = income + max_(0, social_security - taxable_social_security)
        return p.income_bracket.calc(income)
