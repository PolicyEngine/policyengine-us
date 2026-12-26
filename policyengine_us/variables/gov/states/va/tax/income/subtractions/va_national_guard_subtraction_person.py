from policyengine_us.model_api import *


class va_national_guard_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia National Guard pay subtraction for each person"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=27",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions.national_guard_pay
        # Va. Code § 58.1-322.02(8) caps the pay "received by any person", so
        # each spouse has their own cap.
        subtractable = min_(person("va_national_guard_pay", period), p.cap)
        # Va. Code § 58.1-339.8(D)(1): claiming the low-income credit or the
        # Virginia EITC instead forgoes this subtraction.
        claims_credit = person.tax_unit("va_claims_eitc_or_low_income_credit", period)
        eligible = person("is_tax_unit_head_or_spouse", period) & ~claims_credit
        return subtractable * eligible
