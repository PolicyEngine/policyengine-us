from policyengine_us.model_api import *


class va_military_basic_pay_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia military basic pay subtraction for each person"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = "https://law.lis.virginia.gov/vacodefull/title58.1/chapter3/article2/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.tax.income.subtractions.military_basic_pay
        military_pay = person("military_basic_pay", period)
        # Phases in then out dollar for dollar with respect to military pay.
        subtractable = where(
            military_pay < p.threshold,
            military_pay,
            max_(0, (2 * p.threshold) - military_pay),
        )
        # Va. Code § 58.1-339.8(D)(2): claiming the low-income credit or the
        # Virginia EITC instead forgoes this subtraction.
        claims_credit = person.tax_unit("va_claims_eitc_or_low_income_credit", period)
        eligible = person("is_tax_unit_head_or_spouse", period) & ~claims_credit
        return subtractable * eligible
