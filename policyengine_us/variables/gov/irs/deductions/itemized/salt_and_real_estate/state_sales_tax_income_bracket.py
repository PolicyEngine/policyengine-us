from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.tax_unit_taxable_social_security import (
    section_86_base_amounts,
    section_86_taxable_amount,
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


def _untaxed_social_security(benefits, taxable):
    # Hold the benefits, and the part left out of AGI, in the single
    # precision tax_unit_social_security and tax_exempt_social_security are
    # stored in, so whole and fractional amounts land in the same row as main
    # when the same people count.
    return (benefits.astype(np.float32) - taxable).astype(np.float32)


def _benefits_leaving_untaxed(untaxed, tax_unit, period, parameters):
    # The total benefits of which section 86 leaves this much untaxed, given
    # the unit's other income. The untaxed part never falls as benefits rise,
    # so halving the interval finds the total.
    p = parameters(period).gov.irs.social_security.taxability
    other_income = tax_unit("taxable_ss_magi", period).astype(np.float64)
    base_amount, adjusted_base_amount = section_86_base_amounts(tax_unit, period, p)
    low = untaxed.astype(np.float64)
    # A reform can tax all benefits, so keep the divisor above zero.
    high = low / max_(1 - p.rate.additional.benefit_cap, 0.01)
    for _ in range(60):
        total = (low + high) / 2
        combined_income = other_income + p.combined_income_ss_fraction * total
        left = total - section_86_taxable_amount(
            total,
            combined_income,
            max_(0, combined_income - base_amount),
            base_amount,
            adjusted_base_amount,
            p.rate,
        )
        low = where(left < untaxed, total, low)
        high = where(left < untaxed, high, total)
    return high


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
        # The untaxed Social Security of the people counted above: their
        # benefits less the part section 86 taxes on this return. Section 86
        # taxes none of a dependent's benefits here. A separate spouse's
        # taxable part is the share taxable_social_security gives them,
        # figured in double precision because rounding it can miss a row's
        # threshold.
        benefits = person("social_security", period)
        unit_benefits = tax_unit.project(
            tax_unit("tax_unit_social_security_for_taxability", period)
        )
        share = np.zeros(person.count, dtype=np.float64)
        has_benefits = unit_benefits > 0
        share[has_benefits] = (
            benefits[has_benefits].astype(np.float64) / unit_benefits[has_benefits]
        )
        taxable = tax_unit("tax_unit_taxable_social_security", period)
        uncounted_taxable = taxable * tax_unit.sum(
            where(counted | dependent, 0, min_(1, max_(0, share)))
        )
        untaxed = _untaxed_social_security(
            tax_unit.sum(where(counted, benefits, 0)), taxable - uncounted_taxable
        )
        # An amount entered for the unit, as tax_unit_social_security or as
        # tax_exempt_social_security, can differ from the total of the
        # person-level benefits. Add the difference, so that the row takes
        # an entered amount to include any dependents' benefits, as
        # tax_unit_social_security_for_taxability does. The difference is
        # zero when neither amount is entered. A unit total can't show a
        # split between spouses, so all of its difference is the filer's.
        unit_untaxed = tax_unit("tax_exempt_social_security", period)
        entered = unit_untaxed - _untaxed_social_security(
            tax_unit.sum(benefits), taxable
        )
        untaxed = untaxed + entered

        # When a separate return's untaxed amount is entered beside the
        # spouse's own benefits, section 86 can't be refigured from those
        # benefits alone. Split the entered amount, less any dependents'
        # benefits, by the spouse's share of the couple's benefits.
        spouse_benefits = tax_unit.sum(where(counted | dependent, 0, benefits))
        figured = _untaxed_social_security(
            tax_unit("tax_unit_social_security", period), taxable
        )
        # Five cents allows for amounts held in single precision.
        split_entered = (np.abs(unit_untaxed - figured) > 0.05) & (spouse_benefits > 0)
        if np.any(split_entered):
            couple_untaxed = max_(
                0,
                unit_untaxed.astype(np.float64)
                - tax_unit.sum(where(dependent & ~counted, benefits, 0)),
            )
            couple_benefits = tax_unit(
                "tax_unit_social_security_for_taxability", period
            ).astype(np.float64)
            # With only the spouse's benefits entered, the total is the one
            # that leaves the entered amount untaxed, and at least the
            # spouse's benefits. The rest of it is the filer's.
            couple_benefits = where(
                couple_benefits > spouse_benefits + 0.05,
                couple_benefits,
                max_(
                    spouse_benefits,
                    _benefits_leaving_untaxed(
                        couple_untaxed, tax_unit, period, parameters
                    ),
                ),
            )
            filer_share = 1 - spouse_benefits / where(
                split_entered, couple_benefits, np.inf
            )
            untaxed = where(
                split_entered,
                (couple_untaxed * filer_share).astype(np.float32),
                untaxed,
            )
        # A net repayment counts as zero, where main subtracts it.
        income = income + max_(0, untaxed)
        return p.income_bracket.calc(income)
