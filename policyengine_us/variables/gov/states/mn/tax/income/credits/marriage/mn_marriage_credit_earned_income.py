from policyengine_us.model_api import *


class mn_marriage_credit_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Minnesota marriage credit earned income"
    documentation = (
        "Earned income, pension income and Social Security benefits that the "
        "Minnesota marriage credit counts for this person, to the extent "
        "included in Minnesota taxable income."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0675#stat.290.0675.1",
        # 2026 Schedule M1MA, lines 1-4 and their instructions, PDF pages 1-2
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1ma-26.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.tax.income
        # Schedule M1MA lines 1-4: federal amounts, with self-employment
        # income net of the self-employment tax deduction.
        federal_income = add(person, period, p.credits.marriage.income_sources)
        self_employment_tax_deduction = person("self_employment_tax_ald_person", period)
        # Minn. Stat. 290.0675, subd. 1(b) counts each amount only "to the
        # extent included in Minnesota taxable income", so the parts that
        # Minnesota subtracts that year do not count.
        # Candidate: us-mn:marriage-credit-earned-income-state-subtractions
        subtractions = p.subtractions.sources
        excluded = 0
        if "mn_active_duty_military_pay_subtraction" in subtractions:
            # Military pay is subtracted in full under 290.0132, subds. 11-12.
            excluded = excluded + min_(
                person("military_service_income", period),
                person("irs_employment_income", period),
            )
        if "mn_social_security_subtraction" in subtractions:
            # The joint subtraction is shared in proportion to each spouse's
            # taxable benefits, which taxable_social_security splits by
            # Form SSA-1099 box 5 as Schedule M1MA line 4 directs.
            taxable_social_security = person("taxable_social_security", period)
            excluded = excluded + taxable_social_security * _subtracted_fraction(
                person.tax_unit("mn_social_security_subtraction", period),
                person.tax_unit.sum(taxable_social_security),
            )
        if "mn_public_pension_subtraction" in subtractions:
            # Share the joint subtraction only among filers with qualifying
            # pensions, in proportion to each filer's qualifying amount.
            is_dependent = person("is_tax_unit_dependent", period)
            filer_public_pension = (
                person("mn_qualified_public_pension_income", period) * ~is_dependent
            )
            excluded = excluded + filer_public_pension * _subtracted_fraction(
                person.tax_unit("mn_public_pension_subtraction", period),
                person.tax_unit.sum(filer_public_pension),
            )
        # Military retirement pay is not among the income sources: Minnesota
        # subtracts all of it (290.0132, subd. 21).
        return federal_income - self_employment_tax_deduction - excluded


def _subtracted_fraction(subtraction, base):
    # Share of the tax unit's base amount that Minnesota subtracts.
    fraction = np.zeros_like(base)
    mask = base > 0
    fraction[mask] = subtraction[mask] / base[mask]
    return min_(fraction, 1)
