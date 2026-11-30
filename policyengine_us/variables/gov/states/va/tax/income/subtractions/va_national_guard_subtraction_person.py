from policyengine_us.model_api import *


class va_national_guard_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Virginia National Guard pay subtraction allocated to each person"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/"
    )

    def formula(person, period):
        # Allocate the tax-unit subtraction by each filer's share of the pay.
        head_or_spouse = ~person("is_tax_unit_dependent", period)
        pay = person("military_service_income", period) * head_or_spouse
        total_pay = person.tax_unit.sum(pay)
        share = np.divide(
            pay,
            total_pay,
            out=np.zeros_like(pay),
            where=total_pay > 0,
        )
        return person.tax_unit("va_national_guard_subtraction", period) * share
