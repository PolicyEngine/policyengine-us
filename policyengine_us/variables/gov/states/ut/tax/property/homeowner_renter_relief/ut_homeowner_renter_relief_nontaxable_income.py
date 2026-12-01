from policyengine_us.model_api import *


class ut_homeowner_renter_relief_nontaxable_income(Variable):
    value_type = float
    entity = Person
    label = "Utah homeowner's/renter's relief nontaxable income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Amounts excluded from federal adjusted gross income that Utah counts "
        "as nontaxable income (Utah Code 59-2a-101(20)): the listed sources "
        "(gov.states.ut.tax.property.homeowner_renter_relief.nontaxable_income"
        ".sources), plus the Social Security other than social security "
        "disability income, and the unemployment compensation, that federal "
        "adjusted gross income leaves out."
    )
    reference = (
        # PDF pages 3-4
        "https://le.utah.gov/xcode/Title59/Chapter2A/C59-2a_2026010120250507.pdf#page=3",
        "https://files.tax.utah.gov/tax/forms/current/tc-90cb.pdf#page=1",
    )
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.tax.property.homeowner_renter_relief
        listed_sources = add(person, period, p.nontaxable_income.sources)
        social_security = person("social_security", period)
        ssdi = person("social_security_disability", period)
        # A tax unit dependent's taxable Social Security is on their own return
        # (dependent_adjusted_gross_income); taxable_social_security holds only
        # the head's and spouse's.
        is_dependent = person("is_tax_unit_dependent", period)
        taxable_social_security = where(
            is_dependent,
            person("dependent_taxable_social_security", period),
            person("taxable_social_security", period),
        )
        nontaxable_social_security = max_(
            0, social_security - ssdi - taxable_social_security
        )
        taxable_railroad_benefits = where(
            is_dependent,
            person(
                "dependent_taxable_railroad_social_security_equivalent_benefits", period
            )
            + person("taxable_railroad_pension_benefits", period),
            person("taxable_railroad_benefits", period),
        )
        nontaxable_railroad_benefits = max_(
            0,
            person("railroad_benefits", period) - taxable_railroad_benefits,
        )
        total_unemployment_compensation = person(
            "total_unemployment_compensation", period
        )
        taxable_unemployment_compensation = person(
            "taxable_unemployment_compensation", period
        )
        # The compensation federal adjusted gross income leaves out (the IRC
        # 85(c) exclusion of 2020), for dependents, whose own return excludes
        # it (dependent_adjusted_gross_income), and filers alike.
        nontaxable_unemployment_compensation = max_(
            0,
            total_unemployment_compensation - taxable_unemployment_compensation,
        )
        return (
            listed_sources
            + nontaxable_social_security
            + nontaxable_railroad_benefits
            + nontaxable_unemployment_compensation
        )
