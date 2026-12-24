from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)


def _table_income(tax_unit, period, sources, members, separate_spouse):
    person = tax_unit.members
    income = 0
    for source in sources:
        variable = tax_unit.entity.get_variable(source, check_existence=True)
        if variable.entity.is_person:
            amount = tax_unit.sum(where(members, person(source, period), 0))
        else:
            amount = add(tax_unit, period, [source])
            if variable.entity.key != tax_unit.entity.key:
                # TANF is held for the SPM unit, and add gives each of its
                # members an equal share. Take out a separate spouse's.
                group = getattr(person, variable.entity.key)
                share = group(source, period) / group.nb_persons()
                amount = amount - tax_unit.sum(where(separate_spouse, share, 0))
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
        # "If married filing separately, don't include your spouse's income"
        # (page 5). The model's AGI still pools a couple held in one tax
        # unit, so only the spouse's nontaxable items are left out here.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        separate_spouse = (
            tax_unit.project(separate)
            & person("is_tax_unit_spouse", period)
            & ~return_filer
        )
        # The model's AGI also counts the income of any other member who
        # isn't a dependent (irs_gross_income). The items in income_sources
        # count for them too, as on main. Main counts none of
        # return_filer_income_sources, so those count only for the people on
        # the return.
        dependent = person("is_tax_unit_dependent", period)
        counted = (~dependent & ~separate_spouse) | return_filer
        income = _table_income(
            tax_unit, period, p.income_sources, counted, separate_spouse
        )
        income = income + _table_income(
            tax_unit,
            period,
            p.return_filer_income_sources,
            return_filer,
            separate_spouse,
        )
        # Start from the unit's untaxed Social Security, so that an amount
        # entered for the unit, as tax_unit_social_security or as
        # tax_exempt_social_security, counts. Then take out the untaxed
        # benefits of the members who don't count, as
        # tax_unit_social_security_for_taxability does for dependents.
        # Section 86 taxes none of a dependent's benefits on this return. A
        # separate spouse's taxable part is the share taxable_social_security
        # gives them, figured here in double precision because rounding it
        # can miss a row's threshold.
        benefits = person("social_security", period)
        unit_benefits = tax_unit.project(
            tax_unit("tax_unit_social_security_for_taxability", period)
        )
        share = np.zeros(person.count, dtype=np.float64)
        has_benefits = unit_benefits > 0
        share[has_benefits] = (
            benefits[has_benefits].astype(np.float64) / unit_benefits[has_benefits]
        )
        taxable_social_security = min_(1, max_(0, share)) * tax_unit.project(
            tax_unit("tax_unit_taxable_social_security", period)
        )
        untaxed_social_security = benefits - where(
            dependent, 0, taxable_social_security
        )
        uncounted_social_security = tax_unit.sum(
            where(counted, 0, untaxed_social_security)
        )
        social_security = (
            tax_unit("tax_exempt_social_security", period) - uncounted_social_security
        )
        # Hold the result in the single precision main stores
        # tax_exempt_social_security in, so the row matches main's wherever
        # this formula counts the same people.
        income = income + max_(0, social_security.astype(np.float32))
        return p.income_bracket.calc(income)
