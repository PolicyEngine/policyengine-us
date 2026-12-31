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
        "income tax return for IRC 1(g) (Form 8615, line 1): adjusted gross "
        "income less earned income, floored at zero. Includes Alaska "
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
        # The worksheet still counts the waiver pay that adjusted gross income
        # leaves out. Take it off before a business loss is held at zero.
        earned_income = max_(
            person("standard_deduction_worksheet_earned_income_person", period)
            - strike
            - waiver_pay_outside_dependent_agi(person, period, parameters),
            0,
        )
        return max_(0, agi - earned_income)
