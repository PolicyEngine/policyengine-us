from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.tax.income.subtractions.age_deduction.age_deduction_choice import (
    va_age_deduction_choice,
)


class va_claims_age_deduction(Variable):
    value_type = bool
    entity = Person
    label = "Claims the Virginia age deduction"
    documentation = (
        "Whether this head or spouse claims the Virginia age deduction rather "
        "than the disability income subtraction. Nobody claims it when the tax "
        "unit claims the Credit for Low-Income Individuals or the Virginia "
        "Earned Income Credit."
    )
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/",
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-339.8/",
        # PDF pages 16, 26
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions
        disability = person("va_disability_income_subtraction_potential", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        head_claims, spouse_claims, _, _ = va_age_deduction_choice(
            p.age_deduction,
            period.start.year,
            person.tax_unit("age_head", period),
            person.tax_unit("age_spouse", period),
            person.tax_unit.sum(disability * is_head),
            person.tax_unit.sum(disability * is_spouse),
            person.tax_unit("va_age_deduction_agi", period),
            person.tax_unit("filing_status", period),
            person.tax_unit("va_claims_eitc_or_low_income_credit", period),
        )
        return (is_head & head_claims) | (is_spouse & spouse_claims)
