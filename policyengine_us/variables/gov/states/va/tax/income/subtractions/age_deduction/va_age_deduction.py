from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.tax.income.subtractions.age_deduction.age_deduction_choice import (
    va_age_deduction_choice,
    va_age_deduction_total,
)


class va_age_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia age deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/",
        # PDF pages 16-17
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions
        person = tax_unit.members
        disability = person("va_disability_income_subtraction_potential", period)
        head_claims, spouse_claims, head_fixed, spouse_fixed = va_age_deduction_choice(
            p.age_deduction,
            period.start.year,
            tax_unit("age_head", period),
            tax_unit("age_spouse", period),
            tax_unit.sum(disability * person("is_tax_unit_head", period)),
            tax_unit.sum(disability * person("is_tax_unit_spouse", period)),
            tax_unit("va_age_deduction_agi", period),
            tax_unit("filing_status", period),
            tax_unit("va_claims_eitc_or_low_income_credit", period),
        )
        # The worksheet counts only "taxpayers ... claiming an income-based
        # age deduction" (line 1).
        head_fixed_claimant = (head_claims & head_fixed).astype(int)
        spouse_fixed_claimant = (spouse_claims & spouse_fixed).astype(int)
        head_income_based_claimant = (head_claims & ~head_fixed).astype(int)
        spouse_income_based_claimant = (spouse_claims & ~spouse_fixed).astype(int)
        fixed_count = head_fixed_claimant + spouse_fixed_claimant
        income_based_count = head_income_based_claimant + spouse_income_based_claimant
        return va_age_deduction_total(
            p.age_deduction,
            fixed_count,
            income_based_count,
            tax_unit("va_age_deduction_agi", period),
            tax_unit("filing_status", period),
        )
