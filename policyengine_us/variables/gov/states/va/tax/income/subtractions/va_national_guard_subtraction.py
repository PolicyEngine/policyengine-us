from policyengine_us.model_api import *


def capped_va_national_guard_pay(person, period, parameters):
    cap = parameters(
        period
    ).gov.states.va.tax.income.subtractions.national_guard_pay.cap
    qualifying_pay = person("va_qualified_national_guard_pay", period)
    return min_(max_(0, qualifying_pay), cap) * ~person("is_tax_unit_dependent", period)


class va_national_guard_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia national guard pay subtraction"
    defined_for = StateCode.VA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/"
    )

    def formula(tax_unit, period, parameters):
        return tax_unit.sum(
            capped_va_national_guard_pay(tax_unit.members, period, parameters)
        )
