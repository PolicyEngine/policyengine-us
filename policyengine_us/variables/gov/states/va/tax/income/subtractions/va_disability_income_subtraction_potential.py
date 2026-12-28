from policyengine_us.model_api import *


class va_disability_income_subtraction_potential(Variable):
    value_type = float
    entity = Person
    label = "Virginia disability income subtraction for each person if claimed"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=26",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions.disability_income
        subtractable = min_(person("taxable_disability_benefits", period), p.amount)
        return subtractable * person("is_tax_unit_head_or_spouse", period)
