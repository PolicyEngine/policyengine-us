from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    waiver_pay_outside_dependent_agi,
)


class dependent_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Dependent's unearned income for Kiddie Tax"
    unit = USD
    documentation = (
        "Unearned (investment) income on a tax unit dependent's own federal "
        "income tax return for IRC 1(g). The Form 8615 line 1 worksheet "
        "starts from total income. The model adds the IRA deduction back "
        "to adjusted gross income before subtracting net earned income "
        "and flooring the result at zero. Includes Alaska "
        "Permanent Fund Dividends, interest, dividends, capital gains, and "
        "other taxable non-earned income."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1/#g-4",
        "https://www.irs.gov/pub/irs-prior/i8615--2025.pdf#page=2",
    )

    def formula(person, period, parameters):
        agi = person("dependent_adjusted_gross_income", period)
        # IRC 1(g)(4)(A)(i) cross-references IRC 911(d)(2) earned income, which
        # excludes taxable strike benefits paid without personal services.
        # Subtract them only in years (2022+) when earned_income_sources adds them.
        sources = parameters(
            period
        ).gov.irs.income.filing_requirement.dependent.earned_income_sources
        strike = (
            person("taxable_strike_benefits", period)
            if "taxable_strike_benefits" in sources
            else 0
        )
        # A business loss reduces both total and earned income. Keep its
        # sign so that it cannot offset interest on Form 8615.
        earned_income = (
            person("standard_deduction_worksheet_earned_income_person", period)
            - strike
            - waiver_pay_outside_dependent_agi(person, period, parameters)
        )
        ira = (
            person("dependent_traditional_ira_deduction", period)
            if "traditional_ira_deduction" in parameters(period).gov.irs.ald.deductions
            else 0
        )
        return max_(0, agi + ira - earned_income)
