from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.tax.income.subtractions.va_national_guard_subtraction import (
    capped_va_national_guard_pay,
)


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

    def formula(person, period, parameters):
        capped_pay = capped_va_national_guard_pay(person, period, parameters)
        total_capped_pay = person.tax_unit.sum(capped_pay)
        # Allocate even a supplied return total by each filer's capped pay.
        share = np.divide(
            capped_pay,
            total_capped_pay,
            out=person("is_tax_unit_head", period).astype(capped_pay.dtype),
            where=total_capped_pay > 0,
        )
        return person.tax_unit("va_national_guard_subtraction", period) * share
