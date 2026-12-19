from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)


def _table_income(tax_unit, period, sources, members):
    person = tax_unit.members
    income = 0
    for source in sources:
        variable = tax_unit.entity.get_variable(source, check_existence=True)
        if variable.entity.is_person:
            amount = tax_unit.sum(where(members, person(source, period), 0))
        else:
            amount = add(tax_unit, period, [source])
        income = income + amount
    return income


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
        # this return and adds the nontaxable items of the people on it.
        # Dependents count only in family size. The people on the return are
        # the head and a joint spouse, the member of a one-person unit, and,
        # in a larger unit with no head, its oldest member.
        return_filer = charitable_deduction_eligible_members(tax_unit, period)
        # The model's AGI also counts the income of any other member who
        # isn't a dependent (irs_gross_income), such as a spouse on a return
        # marked separate. The items in income_sources count for them too,
        # as on main, so the row stays consistent with that AGI. Main counts
        # none of return_filer_income_sources, so those count only for the
        # people on the return.
        agi_member = ~person("is_tax_unit_dependent", period) | return_filer
        income = _table_income(tax_unit, period, p.income_sources, agi_member)
        income = income + _table_income(
            tax_unit, period, p.return_filer_income_sources, return_filer
        )
        # The part of the Social Security that section 86 leaves out of this
        # return's AGI. Section 86 runs once per return on the benefits of
        # every member who isn't a dependent, so take its taxable amount
        # whole. Adding each person's allocated share instead can miss a
        # row's threshold by a rounding error.
        social_security = tax_unit.sum(
            where(agi_member, person("social_security", period), 0)
        )
        taxable_social_security = tax_unit("tax_unit_taxable_social_security", period)
        # Hold the benefits, and the part left out of AGI, in the single
        # precision main stores tax_unit_social_security and
        # tax_exempt_social_security in, so the row matches main's wherever
        # this formula counts the same people.
        social_security = social_security.astype(np.float32)
        untaxed_social_security = (social_security - taxable_social_security).astype(
            np.float32
        )
        income = income + max_(0, untaxed_social_security)
        return p.income_bracket.calc(income)
