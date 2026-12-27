from policyengine_us.model_api import *


class va_disability_income_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia disability income subtraction for each person"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        # PDF pages 16, 26
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )

    def formula(person, period, parameters):
        # Va. Code § 58.1-322.02(4): "any person who claims a deduction under
        # subdivision 5 of § 58.1-322.03 may not also claim a subtraction
        # under this subdivision."
        potential = person("va_disability_income_subtraction_potential", period)
        claims_age_deduction = person("va_claims_age_deduction", period)
        return where(claims_age_deduction, 0, potential)
