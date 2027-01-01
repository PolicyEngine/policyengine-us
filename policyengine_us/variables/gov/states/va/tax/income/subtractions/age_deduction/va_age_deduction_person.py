from policyengine_us.model_api import *


class va_age_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia age deduction allocated to each person"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/",
        # PDF pages 16-17
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )
    defined_for = StateCode.VA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions.age_deduction
        claims = person("va_claims_age_deduction", period)
        birth_year = period.start.year - person("age", period)
        fixed = birth_year < p.birth_year_limit_for_full_amount
        fixed_claimant = claims & fixed
        income_based_claimant = claims & ~fixed
        # A claimant born before the birth-year limit takes the fixed amount;
        # the income-based claimants split the rest of the tax unit's
        # deduction equally (Age 65 and Older Deduction Worksheet, lines
        # 14-15).
        total = person.tax_unit("va_age_deduction", period)
        fixed_total = person.tax_unit.sum(fixed_claimant) * p.amount
        income_based_total = max_(total - fixed_total, 0)
        income_based_count = person.tax_unit.sum(income_based_claimant)
        share = income_based_total / max_(income_based_count, 1)
        return where(fixed_claimant, p.amount, where(income_based_claimant, share, 0))
